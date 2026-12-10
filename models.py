# models.py
# Our database tables, written as Python classes.
# Each class = one table. Each db.Column = one column.
#
# These are already written so everyone works from the same tables from day one.
#   - User                 -> Teammate A's area
#   - Match, MatchPlayer   -> Teammate B's area
# Need another column? Add it, then tell the group (and delete your local
# instance/game.sqlite so the table gets re-created).

from datetime import datetime, timezone
from flask_login import UserMixin
from extensions import db


def utcnow():
    """The current UTC time without a timezone attached, like the DateTime columns store.

    (datetime.utcnow() does the same thing but is deprecated from Python 3.12 on.)
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)

# The hamster colors players can pick. name -> color used in the game
HAMSTER_COLORS = {
    "brown": "#b07a4f",
    "golden": "#e8b64c",
    "white": "#f4efe6",
    "gray": "#9a9a9a",
    "black": "#4a4040",
    "ginger": "#d9783c",
}

ANIMALS = ["hamster", "cat", "dog"]

class User(UserMixin, db.Model):
    # UserMixin gives Flask-Login what it needs (is_authenticated, get_id, ...)
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)   # NEVER the real password
    hamster_color = db.Column(db.String(20), nullable=False, default="brown")

    animal = db.Column(db.String(10), nullable=False, default="hamster")
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    failed_logins = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


    def __repr__(self):
        return "<User %r>" % self.username


class Match(db.Model):
    # One row per finished match
    id = db.Column(db.Integer, primary_key=True)
    room_code = db.Column(db.String(10), nullable=False)
    rounds = db.Column(db.Integer, nullable=False)
    max_players = db.Column(db.Integer, nullable=False)
    started_at = db.Column(db.DateTime, nullable=False)
    ended_at = db.Column(db.DateTime, nullable=False)
    winner_id = db.Column(db.Integer, db.ForeignKey("user.id"))

    winner = db.relationship("User")
    # match.players -> list of MatchPlayer rows for this match
    players = db.relationship("MatchPlayer", backref="match", lazy=True)

    def __repr__(self):
        return "<Match %r>" % self.room_code


class MatchPlayer(db.Model):
    # One row for each player in each match
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, db.ForeignKey("match.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    total_score = db.Column(db.Integer, nullable=False, default=0)
    food_caught = db.Column(db.Integer, nullable=False, default=0)
    hits_taken = db.Column(db.Integer, nullable=False, default=0)
    best_round_score = db.Column(db.Integer, nullable=False, default=0)
    placement = db.Column(db.Integer, nullable=False)

    # user.match_players -> every MatchPlayer row for that user
    user = db.relationship("User", backref=db.backref("match_players", lazy=True))

    def __repr__(self):
        return "<MatchPlayer user=%r match=%r>" % (self.user_id, self.match_id)
