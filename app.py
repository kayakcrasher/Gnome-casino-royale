#!/usr/bin/env python3
"""GNOME's Casino - small local Texas Hold'em server."""

from flask import Flask, jsonify, render_template, request
from engine import TexasHoldem

app = Flask(__name__)

DEFAULT_NAMES = ["Pip", "Bramble", "Thistle", "Old Oak"]

def make_game(human_count=1, names=None):
    names = (names or DEFAULT_NAMES)[:4]
    names += DEFAULT_NAMES[len(names):4]
    game = TexasHoldem(num_players=4)
    for i, player in enumerate(game.players):
        player.name = names[i]
        player.is_human = i < max(1, min(4, int(human_count)))
    return game


game = make_game()

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/state")
def state():
    return jsonify(game.get_state())

@app.post("/api/new_hand")
def new_hand():
    game.start_new_hand()
    return jsonify(game.get_state())

@app.post("/api/action")
def action():
    data = request.get_json(silent=True) or {}
    action_name = data.get("action")
    try:
        amount = int(data.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0
    if action_name not in {"fold", "check", "call", "bet", "raise"}:
        return jsonify({"error": "Invalid action"}), 400
    game.player_action(action_name, amount)
    return jsonify(game.get_state())

@app.post("/api/reset")
def reset():
    global game
    data = request.get_json(silent=True) or {}
    try:
        human_count = int(data.get("human_count", 1))
    except (TypeError, ValueError):
        human_count = 1
    names = data.get("names")
    if not isinstance(names, list):
        names = DEFAULT_NAMES
    game = make_game(human_count, names)
    return jsonify(game.get_state())

@app.get("/api/health")
def health():
    return jsonify({"ok": True, "game": "gnomes-casino", "players": 4})

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=False)
