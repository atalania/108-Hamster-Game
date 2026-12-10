# auth.py  (owner: Teammate A)
# Sign-up, login, and logout.

import re
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy.exc import IntegrityError

from extensions import db, bcrypt
from models import User, utcnow

auth_bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
MAX_FAILED_LOGINS = 5
LOCKOUT_DURATION = timedelta(minutes=5)


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("pages.lobby"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not USERNAME_RE.match(username):
            flash("Username must be 3–20 characters using only letters, numbers, and underscores.")
            return render_template("signup.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.")
            return render_template("signup.html")

        # bcrypt only uses the first 72 bytes, and newer versions raise instead of truncating.
        if len(password.encode("utf-8")) > 72:
            flash("Password must be 72 characters or fewer.")
            return render_template("signup.html")

        if User.query.filter_by(username=username).first() is not None:
            flash("That username is taken.")
            return render_template("signup.html")

        password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        user = User(
            username=username,
            password_hash=password_hash,
            hamster_color="brown",
            animal="hamster",
        )
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That username is taken.")
            return render_template("signup.html")

        login_user(user)
        return redirect(url_for("pages.lobby"))

    return render_template("signup.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("pages.lobby"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()
        now = utcnow()

        if user and user.locked_until and user.locked_until > now:
            flash("Account temporarily locked due to too many failed attempts. Try again in 5 minutes.")
            return render_template("login.html")

        try:
            password_ok = user is not None and bcrypt.check_password_hash(user.password_hash, password)
        except ValueError:
            password_ok = False

        if user is None or not password_ok:
            if user is not None:
                if user.locked_until and user.locked_until <= now:
                    user.failed_logins = 0
                    user.locked_until = None

                user.failed_logins = (user.failed_logins or 0) + 1
                if user.failed_logins >= MAX_FAILED_LOGINS:
                    user.locked_until = now + LOCKOUT_DURATION
                    user.failed_logins = 0
                db.session.commit()

            flash("Wrong username or password.")
            return render_template("login.html")

        if user.failed_logins or user.locked_until:
            user.failed_logins = 0
            user.locked_until = None
            db.session.commit()

        login_user(user)
        return redirect(url_for("pages.lobby"))

    return render_template("login.html")


# POST only: a plain link (or an image on another website) can't log you out.
@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("See you next time! 🐹")
    return redirect(url_for("pages.index"))
