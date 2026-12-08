from flask import redirect, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user


class SecureAdminIndexView(AdminIndexView):
    """Restrict the main admin dashboard to logged-in admin users."""

    def is_accessible(self):
        # Check that the user is authenticated and has admin privileges
        return current_user.is_authenticated and getattr(current_user, "is_admin", False)

    def inaccessible_callback(self, name, **kwargs):
        # Redirect non-admin or logged-out visitors to the login page
        return redirect(url_for("auth.login"))


class UserAdminView(ModelView):
    """Admin view for User records using only real database columns."""

    # Only allow admins to view or edit user records
    def is_accessible(self):
        return current_user.is_authenticated and getattr(current_user, "is_admin", False)

    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for("auth.login"))

    # Replace these column names with the exact db.Column attributes on your User model
    column_list = ("id", "username", "email", "is_admin")

    # Use only real database columns here (never @property attributes or password hashes)
    column_searchable_list = ("username", "email")
    column_filters = ("is_admin",)

    # Keep fields editable in forms without exposing sensitive fields like password_hash
    form_excluded_columns = ("password_hash",)


def setup_admin(app, db, User):
    """Initialize Flask-Admin and register model views."""
    # Create the Flask-Admin instance with the protected index view
    admin = Admin(
        app,
        name="Chow Down Showdown Admin",
        index_view=SecureAdminIndexView(),
    )

    # Register User using its SQLAlchemy session and real columns
    admin.add_view(UserAdminView(User, db.session))
    return admin
