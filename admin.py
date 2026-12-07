# admin.py  (owner: Teammate A)
# The admin page at /admin, using Flask-Admin.
#
# It's switched OFF until it's protected - an admin page anyone can open
# would let strangers edit or delete our data!

from extensions import db
from models import User, Match, MatchPlayer


def setup_admin(app):
    # TODO (Teammate A):
    # 1. from flask_admin import Admin
    #    from flask_admin.contrib.sqla import ModelView
    #    from flask_login import current_user
    #
    # 2. Make a view class that ONLY lets admins in, e.g. a class
    #    AdminOnlyView(ModelView) with an is_accessible(self) method that
    #    returns current_user.is_authenticated and current_user.is_admin
    #
    # 3. Make a UserView (based on AdminOnlyView) with
    #    column_exclude_list = ["password_hash"]   <- hide the hashes!
    #
    # 4. admin = Admin(app, name="Chow Down Showdown", template_mode="bootstrap3")
    #    admin.add_view(UserView(User, db.session))
    #    admin.add_view(AdminOnlyView(Match, db.session))
    #    admin.add_view(AdminOnlyView(MatchPlayer, db.session))
    #
    # 5. To make yourself an admin: set is_admin to True on your user
    #    (e.g. with a tiny script like create_db.py, or in a Python shell).
    #    Also protect Flask-Admin's main /admin page - search
    #    "Flask-Admin AdminIndexView is_accessible".
    pass
