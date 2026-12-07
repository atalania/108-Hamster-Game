# auth.py  (owner: Teammate A)
# Sign-up, login, and logout.
#
# The pages (templates/login.html and signup.html) already have forms that
# POST "username" and "password" to these routes. Your job is the TODOs below.

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from extensions import db, bcrypt
from models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        # TODO (Teammate A):
        # 1. Check the sign-up rules (see README section 7a):
        #      - username is 3-20 characters, only letters, numbers, and _
        #      - password is at least 8 characters
        #    If a rule fails: flash("...a friendly message...") and
        #    return render_template("signup.html")
        # 2. Check the username isn't taken:
        #      User.query.filter_by(username=username).first()
        # 3. Hash the password:
        #      bcrypt.generate_password_hash(password).decode("utf-8")
        # 4. Make the User, then db.session.add(...) and db.session.commit()
        # 5. login_user(user) and return redirect(url_for("pages.lobby"))

        flash("Sign-up isn't built yet! (Teammate A's TODO in auth.py)")

    return render_template("signup.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        # TODO (Teammate A):
        # 1. Find the user:  User.query.filter_by(username=username).first()
        # 2. Check the password:
        #      bcrypt.check_password_hash(user.password_hash, password)
        # 3. If the user doesn't exist OR the password is wrong:
        #      flash("Wrong username or password.")   <- don't say which one!
        # 4. Otherwise: login_user(user) and redirect(url_for("pages.lobby"))
        #
        # BONUS (brute force): lock the account for 5 minutes
        # after 5 wrong passwords. You'd add failed_logins and locked_until
        # columns to User in models.py.

        flash("Login isn't built yet! (Teammate A's TODO in auth.py)")

    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("See you next time! 🐹")
    return redirect(url_for("pages.index"))
