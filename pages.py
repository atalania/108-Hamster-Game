# pages.py  (owner: Teammate B)
# The regular pages (Jinja templates), the JSON API routes for
# fetch/AJAX, and saving finished matches to the database.

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user

from extensions import db
from models import User, Match, MatchPlayer, ANIMALS, HAMSTER_COLORS

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    return render_template("index.html")


@pages_bp.route("/lobby")
@login_required
def lobby():
    return render_template("lobby.html", animals=ANIMALS, colors=HAMSTER_COLORS)


@pages_bp.route("/profile")
@login_required
def profile():
    # TODO (Teammate B): calculate the real stats from current_user.match_players
    #   - games played       -> how many rows
    #   - wins               -> rows where placement == 1
    #   - total food caught  -> add up food_caught
    #   - personal record    -> the highest best_round_score
    stats = {
        "games_played": 0,
        "wins": 0,
        "food_caught": 0,
        "personal_record": 0,
    }
    return render_template("profile.html", stats=stats, colors=HAMSTER_COLORS)


@pages_bp.route("/leaderboard")
def leaderboard():
    return render_template("leaderboard.html")


@pages_bp.route("/api/leaderboard", methods=["GET"])
def api_leaderboard():
    # TODO (Teammate B): return the top players as JSON, e.g.
    #   {"top_scores": [{"username": "alice", "score": 87}, ...],
    #    "chubbiest": {...}, "iron_stomach": {...}}
    # Look up: SQLAlchemy order_by(...desc()), limit(...), func.max, func.count
    return jsonify({"top_scores": []})


@pages_bp.route("/api/me/color", methods=["PUT"])
@login_required
def api_set_color():
    data = request.get_json(silent=True) or {}
    color = data.get("color")

    # TODO (Teammate B):
    # 1. If color isn't one of HAMSTER_COLORS, return
    #      jsonify({"msg": "Not a valid color"}), 400
    # 2. Otherwise set current_user.hamster_color = color, db.session.commit()
    #    and return jsonify({"msg": "Color updated"}), 200
    return jsonify({"msg": "Not built yet (Teammate B's TODO in pages.py)"}), 501


def save_match_result(result):
    """Saves one finished match. Arielle's game calls this once per match.

    result is a dictionary like:
    {
        "room_code": "HAM42",
        "rounds": 3,
        "max_players": 4,
        "started_at": <datetime>,
        "ended_at": <datetime>,
        "players": [
            {"user_id": 1, "total_score": 42, "food_caught": 20,
             "hits_taken": 3, "best_round_score": 18, "placement": 1},
            ...
        ]
    }
    """
    # TODO (Teammate B):
    # 1. Make a Match(...) from the top-level values.
    #    winner_id = the user_id of the player with placement 1
    # 2. For each player, make a MatchPlayer(...) and add it to match.players
    # 3. db.session.add(match) and db.session.commit()
    #
    # You can test this before the game is done by calling it with made-up data!
    print("save_match_result isn't built yet. It received:", result)
