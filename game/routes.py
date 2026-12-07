# game/routes.py  (owner: Arielle)
from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from game.rooms import rooms, WORLD_WIDTH, WORLD_HEIGHT

game_bp = Blueprint("game", __name__)


@game_bp.route("/game/<code>")
@login_required
def play(code):
    room = rooms.get(code.upper())
    if room is None or current_user.id not in room.players:
        flash("That game doesn't exist or you're not in it.")
        return redirect(url_for("pages.lobby"))
    return render_template("game.html", code=room.code,
                           world_width=WORLD_WIDTH, world_height=WORLD_HEIGHT)
