import os
from flask import redirect, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_admin.form import SecureForm
from flask_login import current_user
from wtforms import PasswordField
from wtforms.validators import Length, Optional

from extensions import bcrypt, db
from models import User


def _is_admin():
    return current_user.is_authenticated and bool(getattr(current_user, "is_admin", False))


class SecureAdminIndexView(AdminIndexView):
    """Restrict access to the admin dashboard to authenticated admin users."""

    def is_accessible(self):
        return _is_admin()

    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for("auth.login"))


class UserAdminView(ModelView):
    """Admin view for managing User records safely."""

    def is_accessible(self):
        return _is_admin()

    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for("auth.login"))

    # SecureForm adds a hidden CSRF token, so another website can't submit this
    # form (for example, to create a new admin) while an admin is logged in.
    form_base_class = SecureForm

    can_create = True
    can_edit = True
    can_delete = True

    # The hash is not a password. Showing it (or saving typed text into it)
    # locks the account out of normal login.
    column_exclude_list = ("password_hash",)
    form_excluded_columns = ("password_hash", "match_players", "created_at")
    form_extra_fields = {
        "password": PasswordField(
            "Password",
            validators=[Optional(), Length(min=8, max=72)],
            description="Required for a new user. Leave blank to keep the current password.",
        ),
    }

    def on_model_change(self, form, model, is_created):
        password = form.password.data or ""
        if password:
            if len(password.encode("utf-8")) > 72:
                raise ValueError("Password must be 72 characters or fewer.")
            model.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        elif is_created:
            raise ValueError("A password is required for a new user.")
        elif not model.password_hash:
            model.password_hash = bcrypt.generate_password_hash(os.urandom(16).hex()).decode("utf-8")
        # populate_obj would otherwise leave a plaintext password attribute on the row.
        if "password" in model.__dict__:
            del model.__dict__["password"]


def setup_admin(app):
    """Attach Flask-Admin and register the User model view."""
    admin = Admin(
        app,
        name="Chow Down Showdown Admin",
        index_view=SecureAdminIndexView(),
    )

    admin.add_view(UserAdminView(User, db.session))
    return admin
