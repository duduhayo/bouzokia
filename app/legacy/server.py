import os
from pathlib import Path

from flask import Flask, send_from_directory

app = Flask(__name__)
LEGACY = Path(__file__).resolve().parent
ROOT = LEGACY.parents[1]

@app.get("/")
def index():
    return send_from_directory(LEGACY, "index.html")

@app.get("/last-update.json")
def last_update():
    return send_from_directory(ROOT, "last-update.json")

@app.get("/venues.json")
def venues():
    return send_from_directory(ROOT, "venues.json")

@app.get("/israel-tavernas.json")
def israel_tavernas():
    return send_from_directory(ROOT, "israel-tavernas.json")

@app.get("/greece-tavernas.json")
def greece_tavernas():
    return send_from_directory(ROOT, "greece-tavernas.json")

@app.get("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000"))
    )
