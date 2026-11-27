import os
import sqlite3
from datetime import date
from flask import Flask, jsonify, request, send_from_directory
from parser import parse

DB = os.path.join(os.path.dirname(__file__), "data", "khata.db")
app = Flask(__name__, static_folder="static")

# Short spoken replies: {key: {lang: text}}
SAY = {
    "confirm": {"en": "{name}, {qty} {item}, {amount} rupees, {type}. Is this correct?",
                "hi": "{name}, {qty} {item}, {amount} rupaye, {type}. Kya yeh sahi hai?",
                "te": "{name}, {qty} {item}, {amount} rupayalu, {type}. Idi sarigga undaa?"},
    "confirm_pay": {"en": "{name} paid {amount} rupees. Is this correct?",
                    "hi": "{name} ne {amount} rupaye diye. Kya yeh sahi hai?",
                    "te": "{name} {amount} rupayalu icharu. Idi sarigga undaa?"},
    "saved": {"en": "Saved.", "hi": "Save ho gaya.", "te": "Save ayindi."},
    "cancel": {"en": "Okay, not saved.", "hi": "Theek hai, save nahi kiya.", "te": "Sare, save cheyyaledu."},
    "owes": {"en": "{name} owes {amount} rupees.", "hi": "{name} ka {amount} rupaye baaki hai.",
             "te": "{name} ki {amount} rupayalu baaki undi."},
    "sales": {"en": "Today you sold {total} rupees. {credit} is credit.",
              "hi": "Aaj {total} rupaye ki bikri hui. {credit} udhaar hai.",
              "te": "Ivala {total} rupayalu ammakam jarigindi. {credit} appu."},
    "ask_amount": {"en": "How many rupees?", "hi": "Kitne rupaye?", "te": "Entha rupayalu?"},
    "ask_name": {"en": "Which customer?", "hi": "Kaun sa grahak?", "te": "Evaru?"},
    "retry": {"en": "I could not understand. Please say it again.",
              "hi": "Samajh nahi aaya. Phir se boliye.", "te": "Artham kaaledu. Malli cheppandi."},
    "remind": {"en": "Hello {name}, you have {amount} rupees pending at the shop. Please pay when you can. Thank you.",
               "hi": "Namaste {name}, dukaan mein aapke {amount} rupaye baaki hain. Jab ho sake de dijiye. Dhanyavaad.",
               "te": "Namaste {name}, dukaanam lo mee {amount} rupayalu baaki unnayi. Veelaite ivvandi. Dhanyavaadalu."},
    "big": {"en": "That is a large amount. Please check.", "hi": "Yeh badi rakam hai. Dobara dekhiye.",
            "te": "Idi pedda mottam. Mallee choodandi."},
}


def say(key, lang, **kw):
    return SAY[key].get(lang, SAY[key]["en"]).format(**kw)


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS entries(
            id INTEGER PRIMARY KEY, day TEXT, customer TEXT, item TEXT,
            qty TEXT, amount INTEGER, type TEXT)""")
        if con.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 0:
            today = date.today().isoformat()
            for c, i, q, a, t in [("Bhavani", "rice", "2 kg", 80, "credit"),
                                  ("Ramesh", "oil", "1 litre", 140, "credit"),
                                  ("Lakshmi", "sugar", "1 kg", 45, "cash"),
                                  ("Suresh", "dal", "2 kg", 220, "credit"),
                                  ("Anitha", "tea", "1 packet", 60, "cash")]:
                con.execute("INSERT INTO entries(day,customer,item,qty,amount,type) VALUES(?,?,?,?,?,?)",
                            (today, c, i, q, a, t))


def balance(name):
    with db() as con:
        r = con.execute("""SELECT COALESCE(SUM(CASE type WHEN 'credit' THEN amount
                           WHEN 'payment' THEN -amount ELSE 0 END),0) b
                           FROM entries WHERE lower(customer)=lower(?)""", (name,)).fetchone()
    return r["b"]


def names():
    with db() as con:
        return [r["customer"] for r in con.execute("SELECT DISTINCT customer FROM entries")]


@app.get("/")
def home():
    return send_from_directory("static", "index.html")


@app.post("/api/parse")
def api_parse():
    data = request.get_json(force=True)
    lang = data.get("lang", "en")
    pending = data.get("pending")
    p = parse(data.get("text", ""), names())
    if pending and pending.get("need") == "amount" and p["amount"]:
        pending.update(amount=p["amount"])
        p = {**pending, "intent": pending["intent"]}
    elif pending and pending.get("need") == "name" and p["name"]:
        pending.update(name=p["name"])
        p = {**pending}
    it = p["intent"]
    if it in ("yes", "no"):
        return jsonify(intent=it)
    if it == "unknown":
        return jsonify(intent="retry", speak=say("retry", lang))
    if it in ("sale", "payment", "balance", "remind") and not p["name"]:
        p["need"] = "name"
        return jsonify(intent="ask", pending=p, speak=say("ask_name", lang))
    if it in ("sale", "payment") and not p["amount"]:
        p["need"] = "amount"
        return jsonify(intent="ask", pending=p, speak=say("ask_amount", lang))
    if it == "sale":
        big = p["amount"] > 5000
        txt = say("confirm", lang, name=p["name"], qty=p["qty"] or "", item=p["item"] or "",
                  amount=p["amount"], type=p["type"])
        return jsonify(intent="confirm", entry=p, speak=(say("big", lang) + " " if big else "") + txt)
    if it == "payment":
        return jsonify(intent="confirm", entry=p,
                       speak=say("confirm_pay", lang, name=p["name"], amount=p["amount"]))
    if it == "balance":
        b = balance(p["name"])
        return jsonify(intent="answer", speak=say("owes", lang, name=p["name"], amount=b))
    if it == "remind":
        b = balance(p["name"])
        return jsonify(intent="answer", speak=say("remind", lang, name=p["name"], amount=b))
    if it == "sales_today":
        with db() as con:
            r = con.execute("""SELECT COALESCE(SUM(amount),0) t,
                COALESCE(SUM(CASE type WHEN 'credit' THEN amount END),0) c
                FROM entries WHERE day=? AND type!='payment'""", (date.today().isoformat(),)).fetchone()
        return jsonify(intent="answer", speak=say("sales", lang, total=r["t"], credit=r["c"]))
    return jsonify(intent="retry", speak=say("retry", lang))


@app.post("/api/confirm")
def api_confirm():
    data = request.get_json(force=True)
    e, lang = data["entry"], data.get("lang", "en")
    with db() as con:
        con.execute("INSERT INTO entries(day,customer,item,qty,amount,type) VALUES(?,?,?,?,?,?)",
                    (date.today().isoformat(), e["name"], e.get("item") or "", e.get("qty") or "",
                     e["amount"], e["type"]))
    return jsonify(speak=say("saved", lang))


@app.get("/api/entries")
def api_entries():
    with db() as con:
        rows = con.execute("SELECT * FROM entries ORDER BY id DESC LIMIT 8").fetchall()
        total = con.execute("SELECT COALESCE(SUM(amount),0) FROM entries WHERE day=? AND type!='payment'",
                            (date.today().isoformat(),)).fetchone()[0]
    return jsonify(entries=[dict(r) for r in rows], total=total)


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000)
