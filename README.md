# Bol Khata

Voice-first credit notebook (udhaar ledger) for small shopkeepers in India.
Speak in Telugu, Hindi or English (or mix them) and the entry is saved.

## Run (one command)
    docker compose up --build
Open http://localhost:8000 in **Chrome**. No secret keys are needed.

## Try these
- "Bhavani took 2 kg rice, 80 rupees, credit"  then say "yes"
- "How much does Bhavani owe?"
- "How much did I sell today?"
- "Bhavani paid 50 rupees"
- "Remind Bhavani"

Voice uses the browser's built-in speech tools. If voice is not available,
type in the box instead. Wrong or unclear input is never saved: the app
asks again, and always reads the entry back for a yes or no first.

## Files
- `app.py` server, database and spoken replies
- `parser.py` understands names, items, amounts and mixed-language numbers
- `static/index.html` the screen
