"""
3DS Now Playing - Backend per Railway
Espone /api/now-playing con lo stato attuale del 3DS
Update manuale via POST /api/update (con API_KEY)
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import os
import json
import time
from datetime import datetime

app = Flask(__name__)
CORS(app)  # Permette chiamate dal sito Vercel

# ─── Config da variabili d'ambiente Railway ───────────────────────────────────
API_KEY      = os.environ.get("API_KEY", "cambia-questa-chiave-segreta")
FRIEND_CODE  = os.environ.get("FRIEND_CODE", "2846-9814-5623")

# ─── Stato in memoria (persiste finché il server è su) ───────────────────────
state = {
    "online":      False,
    "game_title":  None,
    "game_id":     None,
    "cover_url":   None,
    "platform":    "3DS",
    "updated_at":  None,
    "friend_code": FRIEND_CODE,
}

# ─── Database titoli 3DS (title_id → nome gioco) ─────────────────────────────
# Fonte: 3dsdb / eShop title IDs comuni
TITLE_DB = {
    "0004000000030800": "Mario Kart 7",
    "0004000000030600": "Super Mario 3D Land",
    "000400000008C300": "Animal Crossing: New Leaf",
    "0004000000086300": "The Legend of Zelda: Ocarina of Time 3D",
    "0004000000125500": "The Legend of Zelda: A Link Between Worlds",
    "0004000000125600": "The Legend of Zelda: Majora's Mask 3D",
    "000400000F700E00": "Pokémon X",
    "000400000F700F00": "Pokémon Y",
    "000400000175E000": "Pokémon Omega Ruby",
    "000400000175F000": "Pokémon Alpha Sapphire",
    "0004000000164800": "Pokémon Sun",
    "0004000000175E00": "Pokémon Moon",
    "00040000001B5000": "Pokémon Ultra Sun",
    "00040000001B5100": "Pokémon Ultra Moon",
    "000400000007AE00": "Fire Emblem: Awakening",
    "0004000000102C00": "Fire Emblem Fates",
    "000400000010AB00": "Bravely Default",
    "0004000000098400": "Kid Icarus: Uprising",
    "000400000008DF00": "New Super Mario Bros. 2",
    "0004000000030400": "Pilotwings Resort",
    "000400000008A100": "Luigi's Mansion: Dark Moon",
    "0004000000086400": "StarFox 64 3D",
    "0004000000086100": "The Legend of Zelda: Ocarina of Time 3D",
    "0004000000054000": "Pokémon Mystery Dungeon: Gates to Infinity",
    "000400000011C400": "Kirby: Planet Robobot",
    "0004000000131400": "Monster Hunter Stories",
    "000400000018A400": "Dragon Quest VIII",
    "000400000010DE00": "Professor Layton and the Miracle Mask",
    "0004000000132700": "Mario & Luigi: Paper Jam",
    "0004000000117200": "Yo-Kai Watch",
    "0004000000172400": "Yo-Kai Watch 2",
    "000400000018EE00": "Super Mario Maker for Nintendo 3DS",
}

def get_cover_url(title_id: str, game_title: str) -> str:
    """Restituisce l'URL della copertina da TheGamesDB o un placeholder."""
    # Titoli comuni con cover dirette
    cover_map = {
        "Mario Kart 7":                          "https://cdn.thegamesdb.net/images/original/boxart/front/48767-1.jpg",
        "Animal Crossing: New Leaf":             "https://cdn.thegamesdb.net/images/original/boxart/front/48783-1.jpg",
        "Pokémon X":                             "https://cdn.thegamesdb.net/images/original/boxart/front/42498-1.jpg",
        "Pokémon Y":                             "https://cdn.thegamesdb.net/images/original/boxart/front/42499-1.jpg",
        "Pokémon Omega Ruby":                    "https://cdn.thegamesdb.net/images/original/boxart/front/48869-1.jpg",
        "Pokémon Alpha Sapphire":                "https://cdn.thegamesdb.net/images/original/boxart/front/48870-1.jpg",
        "Pokémon Sun":                           "https://cdn.thegamesdb.net/images/original/boxart/front/56678-1.jpg",
        "Pokémon Moon":                          "https://cdn.thegamesdb.net/images/original/boxart/front/56679-1.jpg",
        "Fire Emblem: Awakening":                "https://cdn.thegamesdb.net/images/original/boxart/front/48785-1.jpg",
        "The Legend of Zelda: Ocarina of Time 3D": "https://cdn.thegamesdb.net/images/original/boxart/front/48768-1.jpg",
        "The Legend of Zelda: A Link Between Worlds": "https://cdn.thegamesdb.net/images/original/boxart/front/48777-1.jpg",
        "Super Mario 3D Land":                   "https://cdn.thegamesdb.net/images/original/boxart/front/48770-1.jpg",
        "Kid Icarus: Uprising":                  "https://cdn.thegamesdb.net/images/original/boxart/front/48790-1.jpg",
    }
    return cover_map.get(game_title) or f"https://placehold.co/210x294/0d0020/7c3aff?text={game_title[:12].replace(' ', '+')}"


# ─── ROUTES ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return jsonify({
        "service": "3DS Now Playing API",
        "friend_code": FRIEND_CODE,
        "status": "online",
        "endpoints": {
            "GET  /api/now-playing": "Stato corrente del 3DS",
            "POST /api/update":      "Aggiorna stato manualmente (richiede API_KEY)",
            "POST /api/online":      "Imposta online/offline (richiede API_KEY)",
        }
    })

@app.route("/api/now-playing")
def now_playing():
    """Endpoint pubblico — il sito Vercel lo chiama ogni 30s."""
    return jsonify({
        **state,
        "timestamp": int(time.time()),
    })

@app.route("/api/update", methods=["POST"])
def update():
    """
    Aggiorna lo stato del gioco corrente.
    Body JSON:
      { "key": "...", "title_id": "0004000000030800", "game_title": "Mario Kart 7", "online": true }
    Oppure solo game_title senza title_id (ricerca nel DB).
    """
    data = request.get_json(silent=True) or {}

    if data.get("key") != API_KEY:
        return jsonify({"error": "Unauthorized"}), 401

    title_id   = data.get("title_id")
    game_title = data.get("game_title")
    online     = data.get("online", True)

    # Risolvi nome dal title_id se non fornito
    if title_id and not game_title:
        game_title = TITLE_DB.get(title_id.upper(), f"Titolo {title_id[:8]}…")

    state["online"]     = online
    state["game_title"] = game_title if online else None
    state["game_id"]    = title_id   if online else None
    state["cover_url"]  = get_cover_url(title_id or "", game_title or "") if (online and game_title) else None
    state["updated_at"] = datetime.utcnow().isoformat() + "Z"

    return jsonify({"ok": True, "state": state})

@app.route("/api/online", methods=["POST"])
def set_online():
    """Imposta rapidamente online/offline senza cambiare il gioco."""
    data = request.get_json(silent=True) or {}

    if data.get("key") != API_KEY:
        return jsonify({"error": "Unauthorized"}), 401

    state["online"]     = bool(data.get("online", False))
    state["updated_at"] = datetime.utcnow().isoformat() + "Z"
    if not state["online"]:
        state["game_title"] = None
        state["game_id"]    = None
        state["cover_url"]  = None

    return jsonify({"ok": True, "state": state})

@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
