import os
from flask import Flask, send_from_directory

app = Flask(__name__)

@app.get("/")
def index():
    return send_from_directory(".", "index.html")

@app.get("/last-update.json")
def last_update():
    return send_from_directory(".", "last-update.json")

@app.get("/venues.json")
def venues():
    return send_from_directory(".", "venues.json")

@app.get("/israel-tavernas.json")
def israel_tavernas():
    return send_from_directory(".", "israel-tavernas.json")

@app.get("/greece-tavernas.json")
def greece_tavernas():
    return send_from_directory(".", "greece-tavernas.json")

@app.get("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000"))
    )
