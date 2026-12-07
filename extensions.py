# extensions.py
# The Flask extensions we use, created in one place.
# app.py connects them to the app. Every other file imports them from here,
# e.g.  from extensions import db
#
# (They live in their own file so we don't get "circular import" errors
#  when auth.py, pages.py, etc. all need the same db object.)

from flask_sqlalchemy import SQLAlchemy   
from flask_bcrypt import Bcrypt           
from flask_login import LoginManager     
from flask_socketio import SocketIO       

db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()
socketio = SocketIO()
