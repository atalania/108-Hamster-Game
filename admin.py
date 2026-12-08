# admin.py  (owner: Teammate A)
# The admin page at /admin, using Flask-Admin.
#
# It's switched OFF until it's protected - an admin page anyone can open
# would let strangers edit or delete our data!

from flask import redirect, url_for, request
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user

from extensions import db
from models import User, Match, MatchPlayer

class AdminOnlyMixin:
    def is_accessible(self):
        return current_user.is_authenticated and bool(getattr(current_user, "is_admin", False))

    def inaccessible_callback(self, name, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.url))
        return redirect(url_for("pages.index"))


class SecureAdminIndexView(AdminOnlyMixin, AdminIndexView):
    pass


class AdminOnlyModelView(AdminOnlyMixin, ModelView):
    pass


class UserAdminView(AdminOnlyModelView):
    column_exclude_list = ["password_hash"]
    form_excluded_columns = ["password_hash"]
    column_searchable_list = ["username"]
    column_filters = ["is_admin", "animal", "hamster_color"]


class MatchAdminView(AdminOnlyModelView):
    column_list = ["id", "room_code", "rounds", "max_players", "started_at", "ended_at", "winner"]
    column_filters = ["room_code", "rounds", "max_players"]


class MatchPlayerAdminView(AdminOnlyModelView):
    column_list = ["id", "match", "user", "total_score", "food_caught", "hits_taken", "best_round_score", "placement"]
    column_filters = ["placement"]

def setup_admin(app):

    admin = Admin(
        app,
        name="Chow Down Showdown",
        index_view=SecureAdminIndexView(),
        template_mode="bootstrap3",
    )
    admin.add_view(UserAdminView(User, db.session))
    admin.add_view(MatchAdminView(Match, db.session))
    admin.add_view(MatchPlayerAdminView(MatchPlayer, db.session))

pass
