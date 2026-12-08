from flask import redirect, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user
from models import User, db


class SecureAdminIndexView(AdminIndexView):
    """Restrict access to the admin dashboard to authenticated admin users."""

    def is_accessible(self):
        # Verify the user is signed in and has admin privileges
        return current_user.is_authenticated and bool(getattr(current_user, "is_admin", False))

    def inaccessible_callback(self, name, **kwargs):
        # Send unauthorized or signed-out visitors to the login route
        return redirect(url_for("auth.login"))

class UserAdminView(ModelView):
    """Admin view for User records using only real database columns."""

class UserAdminView(ModelView):
    """Admin view for managing User records safely."""

    def is_accessible(self):
        # Verify the user is signed in and has admin privileges
        return current_user.is_authenticated and bool(getattr(current_user, "is_admin", False))

    def inaccessible_callback(self, name, **kwargs):
        # Send unauthorized or signed-out visitors to the login route
        return redirect(url_for("auth.login"))

    can_create = True
    can_edit = True
    can_delete = True


def setup_admin(app):
    """Attach Flask-Admin and register the User model view."""
    admin = Admin(
        app,
        name="Chow Down Showdown Admin",
        index_view=SecureAdminIndexView(),
    )

    admin.add_view(UserAdminView(User, db.session))
    return admin
