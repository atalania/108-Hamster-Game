# app.py  (owner: Arielle - ask before editing)
# Starts everything: config, database, login, Socket.IO, and all the routes.
#
# Run locally with:   python app.py
# Then open:          http://localhost:5000

import os
from dotenv import load_dotenv
from flask import Flask, redirect, url_for, abort
from flask_login import login_user
from sqlalchemy import text

from extensions import db, bcrypt, login_manager, socketio

# Load secrets from the .env file (never commit secrets)
load_dotenv()

app = Flask(__name__)

# Render sets RENDER=true on its servers. Anything with a real database counts as live too.
IS_LIVE = bool(os.environ.get("RENDER") or os.environ.get("DATABASE_URL"))

# The secret key signs the login cookie. With the made-up fallback below, anyone who
# has read this file could forge a cookie and log in as any user (admins included),
# so the live site refuses to start without a real one.
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    if IS_LIVE:
        raise RuntimeError("SECRET_KEY is not set. Add a long random SECRET_KEY in Render's Environment settings.")
    secret_key = "dev-only-secret-change-me"
app.config["SECRET_KEY"] = secret_key

# Cookies: "Lax" stops other websites from sending forms here with your login attached.
# On Render the site is HTTPS, so the cookie can also be marked Secure.
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("RENDER"))

# Use PostgreSQL on Render if DATABASE_URL is set, otherwise a local SQLite file
database_url = os.environ.get("DATABASE_URL") or "sqlite:///game.sqlite"
if database_url.startswith("postgres://"):
    # SQLAlchemy wants "postgresql://", some hosts give "postgres://"
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Connect the extensions to our app
db.init_app(app)
bcrypt.init_app(app)
login_manager.init_app(app)
login_manager.login_view = "auth.login"   # where @login_required sends logged-out people
login_manager.login_message = "Please log in first!"
socketio.init_app(app)

# ---------- Models + login ----------
from models import User


@login_manager.user_loader
def load_user(user_id):
    # Flask-Login calls this to turn the id stored in the session back into a User
    return db.session.get(User, int(user_id))


# ---------- Routes ----------
# Each person's routes live in their own file as a "Blueprint".
# A Blueprint works just like @app.route, it just lets us split routes into files.
from auth import auth_bp          # Teammate A
from pages import pages_bp        # Teammate B
from game.routes import game_bp   # Arielle

app.register_blueprint(auth_bp)
app.register_blueprint(pages_bp)
app.register_blueprint(game_bp)

from admin import setup_admin     # Teammate A
setup_admin(app)

import game.events  # noqa: E402,F401  (registers the Socket.IO events - Arielle)


# ---------- Dev-only shortcut ----------
# Lets us test the lobby/game before sign-up and login are finished.
# Visit http://localhost:5000/dev/login/alice  (use a different name in an
# incognito window to test with a second player).
# This ONLY works when running locally with debug on - it's 404 on the live site.
@app.route("/dev/login/<username>")
def dev_login(username):
    if not app.debug or IS_LIVE:
        abort(404)
    user = User.query.filter_by(username=username).first()
    if user is not None and user.is_admin:
        # No password is checked here, so never use it to become an admin.
        abort(403)
    if user is None:
        user = User(username=username,
                    password_hash=bcrypt.generate_password_hash(os.urandom(16).hex()).decode("utf-8"))
        db.session.add(user)
        db.session.commit()
    login_user(user)
    return redirect(url_for("pages.lobby"))


# Create any missing tables (safe to run every time - it never deletes data)
with app.app_context():
    db.create_all()
    # create_all() never changes a table that already exists, so a database made
    # before these indexes were added (like the one on Render) gets them here.
    # The names match what SQLAlchemy uses, so a brand-new database just skips them.
    try:
        with db.engine.begin() as connection:
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_match_player_user_id ON match_player (user_id)"))
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_match_player_match_id ON match_player (match_id)"))
    except Exception as error:
        app.logger.warning("Couldn't add the match_player indexes: %s", error)


if __name__ == "__main__":
    # Local testing only. (allow_unsafe_werkzeug stops an error when running from
    # an editor's Run button. The live site uses gunicorn instead - see README.)
    # Never set debug on the live site: it turns on /dev/login and Werkzeug's debugger.
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)
