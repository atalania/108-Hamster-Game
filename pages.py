# pages.py  (owner: Teammate B)
# The regular pages (Jinja templates), the JSON API routes for
# fetch/AJAX, and saving finished matches to the database.

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

from extensions import db
from models import User, Match, MatchPlayer, ANIMALS, HAMSTER_COLORS
from sqlalchemy import case, func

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
    # One SQL query adds everything up, instead of loading every match row into Python.
    row = (
        db.session.query(
            func.count(MatchPlayer.id),
            func.sum(case((MatchPlayer.placement == 1, 1), else_=0)),
            func.sum(MatchPlayer.food_caught),
            func.max(MatchPlayer.best_round_score),
        )
        .filter(MatchPlayer.user_id == current_user.id)
        .one()
    )
    games_played, wins, food_caught, personal_record = row

    stats = {
        "games_played": int(games_played or 0),
        "wins": int(wins or 0),
        "food_caught": int(food_caught or 0),
        "personal_record": int(personal_record or 0),
    }
    return render_template("profile.html", stats=stats)


@pages_bp.route("/leaderboard")
def leaderboard():
    return render_template("leaderboard.html")


@pages_bp.route("/api/leaderboard", methods=["GET"])
def api_leaderboard():
    # top players by highest personal record (best_round_score)
    top_rows = (
        db.session.query(
            User.username,
            func.max(MatchPlayer.best_round_score).label("best_score"),
        )
        .join(MatchPlayer, MatchPlayer.user_id == User.id)
        .group_by(User.id, User.username)
        .order_by(func.max(MatchPlayer.best_round_score).desc())
        .limit(10)
        .all()
    )
    top_scores = [
        {"username": r.username, "score": int(r.best_score or 0)}
        for r in top_rows
    ]

    # biggest Appetite: most food_caught in a single match
    appetite_row = (
        db.session.query(
            User.username,
            func.max(MatchPlayer.food_caught).label("max_food"),
        )
        .join(MatchPlayer, MatchPlayer.user_id == User.id)
        .group_by(User.id, User.username)
        .order_by(func.max(MatchPlayer.food_caught).desc())
        .first()
    )
    biggest_appetite = (
        {"username": appetite_row.username, "food_caught": int(appetite_row.max_food or 0)}
        if appetite_row
        else None
    )

    # iron Stomach: fewest hits per game (minimum 5 games played).
    # An average, so playing more games doesn't count against you.
    avg_hits = func.avg(MatchPlayer.hits_taken)
    iron_row = (
        db.session.query(
            User.username,
            func.sum(MatchPlayer.hits_taken).label("total_hits"),
            avg_hits.label("avg_hits"),
            func.count(MatchPlayer.id).label("games"),
        )
        .join(MatchPlayer, MatchPlayer.user_id == User.id)
        .group_by(User.id, User.username)
        .having(func.count(MatchPlayer.id) >= 5)
        .order_by(avg_hits.asc(), func.count(MatchPlayer.id).desc())
        .first()
    )
    iron_stomach = (
        {
            "username": iron_row.username,
            "hits_taken": int(iron_row.total_hits or 0),
            "avg_hits": round(float(iron_row.avg_hits or 0), 2),
            "games_played": int(iron_row.games or 0),
        }
        if iron_row
        else None
    )

    top_score_holder = top_scores[0] if top_scores else None

    return jsonify({
        "top_scores": top_scores,
        "top_score": top_score_holder,
        "biggest_appetite": biggest_appetite,
        "chubbiest": biggest_appetite,
        "iron_stomach": iron_stomach,
    })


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
    #print("save_match_result isn't built yet. It received:", result)
    players_data = [
        p for p in result.get("players", [])
        if isinstance(p.get("user_id"), int) and p["user_id"] > 0
    ]
    if not players_data:
        return
    winner = next((p for p in players_data if p.get("placement") == 1), None)
    winner_id = winner.get("user_id") if winner else None

    match = Match(
        room_code=result["room_code"],
        rounds=result["rounds"],
        max_players=result["max_players"],
        started_at=result["started_at"],
        ended_at=result["ended_at"],
        winner_id=winner_id,
    )

    for p in players_data:
        mp = MatchPlayer(
            user_id=p["user_id"],
            total_score=p.get("total_score", 0),
            food_caught=p.get("food_caught", 0),
            hits_taken=p.get("hits_taken", 0),
            best_round_score=p.get("best_round_score", 0),
            placement=p["placement"],
        )
        match.players.append(mp)

    try:
        db.session.add(match)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
