# create_db.py
# Creates all the database tables.
# app.py already does this when it starts, so you usually don't need this.
# Use it after deleting instance/game.sqlite to start fresh.

from app import app
from extensions import db

with app.app_context():
    db.create_all()
    print("Database tables created!")
