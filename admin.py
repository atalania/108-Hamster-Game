from flask import redirect, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user
from models import User, db


class SecureAdminIndexView(AdminIndexView):
    """Restrict the main admin dashboard to logged-in admin users."""

    def is_accessible(self):
        # Allow access only when the visitor is logged in and has admin privileges
        return current_user.is_authenticated and getattr(current_user, "is_admin", False)

    def inaccessible_callback(self, name, **kwargs):
        # Send unauthorized or logged-out visitors to the login page
        return redirect(url_for("auth.login"))


class UserAdminView(ModelView):
    """Admin view for User records using only real database columns."""

    def is_accessible(self):
        # Allow access only when the visitor is logged in and has admin privileges
        return current_user.is_authenticated and getattr(current_user, "is_admin", False)

    def inaccessible_callback(self, name, **kwargs):
        # Send unauthorized or logged-out visitors to the login page
        return redirect(url_for("auth.login"))

  
    column_list = ("id", "username", "email", "is_admin")
    column_searchable_list = ("username", "email")
    column_filters = ("is_admin",)
    form_excluded_columns = ("password_hash",)


def setup_admin(app):
    """Initialize Flask-Admin and register model views."""
    admin = Admin(
        app,
        name="Chow Down Showdown Admin",
        index_view=SecureAdminIndexView(),
    )


    admin.add_view(UserAdminView(User, db.session))
    return admin
