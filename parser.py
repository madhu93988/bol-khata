"""Rule-based parser for spoken shop entries (Telugu / Hindi / English).
No API keys needed. Turns text like "Bhavani took 2 kg rice, 80 rupees, credit"
into name, item, qty, amount and type."""
import re

NUMS = {
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    # Hindi
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "das": 10, "bees": 20,
    "tees": 30, "chalis": 40, "pachaas": 50, "saath": 60, "sattar": 70,
    "assi": 80, "nabbe": 90,
    # Telugu
    "okati": 1, "rendu": 2, "moodu": 3, "nalugu": 4, "aidu": 5, "padi": 10,
    "iravai": 20, "muppai": 30, "nalabhai": 40, "yabhai": 50, "aravai": 60,
    "debbai": 70, "enabhai": 80, "tombhai": 90,
}
HUNDRED = {"hundred", "sau", "vanda"}
UNITS = {"kg", "kilo", "kilos", "litre", "liter", "packet", "packets",
         "piece", "pieces", "dozen", "gram", "grams"}
MONEY = {"rupees", "rupee", "rs", "rupaye", "rupaiye", "rupayalu", "₹"}
CREDIT = {"credit", "udhaar", "udhar", "baaki", "appu", "bakaya"}
PAID = {"paid", "pay", "gave", "chukaya", "jama", "kattaru", "icharu", "received"}
REMIND = {"remind", "reminder", "yaad", "gurthu"}
ASK = {"how", "kitna", "entha", "owe", "owes", "balance"}
TODAY = {"today", "aaj", "ivala", "inniki"}
SALES = {"sold", "sale", "sales", "bikri", "ammakam", "sell"}
YES = {"yes", "haan", "han", "avunu", "ok", "correct", "sahi", "yeah"}
NO = {"no", "nahi", "nahin", "kadu", "wrong", "galat"}
STOP = {"how", "much", "does", "did", "do", "the", "a", "my", "i", "to", "ko",
        "took", "bought", "paid", "remind", "what", "is", "has", "kitna", "entha"}


def tokens(text):
    return re.findall(r"[\w₹]+", text.lower())


def numbers(toks):
    """Return list of (index, value). Handles '2 hundred' / 'do sau'."""
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        v = int(t) if t.isdigit() else NUMS.get(t)
        if t in HUNDRED:
            v = 100
        if v is not None:
            if i + 1 < len(toks) and toks[i + 1] in HUNDRED and v < 10:
                v, i = v * 100, i + 1
            out.append((i, v))
        i += 1
    return out


def find_name(toks, known):
    for t in toks:
        if t in known:
            return t.title()
    for t in toks:
        if t not in STOP and t not in NUMS and not t.isdigit() \
                and t not in CREDIT and t not in PAID and t not in TODAY:
            return t.title()
    return None


def parse(text, known_names=()):
    toks = tokens(text)
    known = {n.lower() for n in known_names}
    res = {"intent": "unknown", "name": None, "item": None, "qty": None,
           "amount": None, "type": None}
    if not toks:
        return res
    if set(toks) & YES:
        res["intent"] = "yes"
        return res
    if set(toks) & NO:
        res["intent"] = "no"
        return res
    nums = numbers(toks)
    res["name"] = find_name(toks, known)
    # amount: number next to a money word, else the last number
    amount = None
    for i, v in nums:
        if (i + 1 < len(toks) and toks[i + 1] in MONEY) or (i > 0 and toks[i - 1] in MONEY):
            amount = v
    # quantity and item: number followed by a unit, then the item word
    for i, v in nums:
        if i + 1 < len(toks) and toks[i + 1] in UNITS:
            res["qty"] = f"{v} {toks[i + 1]}"
            if i + 2 < len(toks) and toks[i + 2] not in MONEY | CREDIT:
                res["item"] = toks[i + 2]
            if amount is None and len(nums) > 1:
                amount = nums[-1][1]
    if amount is None and nums and res["qty"] is None:
        amount = nums[-1][1]
    res["amount"] = amount
    if res["item"] is None and amount:  # no quantity said: item is the first plain word after the name
        for t in toks:
            if t.title() != res["name"] and t not in STOP | MONEY | CREDIT | PAID | UNITS \
                    and t not in NUMS and not t.isdigit() and t not in HUNDRED and t != "diya":
                res["item"] = t
                break
    s = set(toks)
    if s & REMIND:
        res["intent"] = "remind"
    elif s & TODAY and s & SALES:
        res["intent"] = "sales_today"
    elif s & PAID and amount:
        res["intent"], res["type"] = "payment", "payment"
    elif s & ASK:
        res["intent"] = "balance"
    elif amount or res["item"]:
        res["intent"] = "sale"
        res["type"] = "credit" if s & CREDIT else "cash"
    return res
