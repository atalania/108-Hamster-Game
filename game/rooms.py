# game/rooms.py  (owner: Arielle)
# All the game rules, as Python classes:
#   Hamster      - one player
#   FallingItem  - one piece of food (or a fork!) falling from the table
#   Room         - one lobby/match with its players, items, and timers
#
# Everything here is plain Python - no Flask or Socket.IO - so it's easy
# to test and tweak. All the numbers to tune the game feel are at the top.

import random
import string
import threading
from datetime import datetime

from models import ANIMALS, HAMSTER_COLORS

# ---------- Tuning ----------
WORLD_WIDTH = 800          # the game world is 800 x 500 "units"; the browser scales it
WORLD_HEIGHT = 500
FLOOR_Y = 440              # items that reach this height land in a hamster's mouth (or not)
ITEM_SIZE = 40

TICK_RATE = 20             # game updates per second
ROUND_SECONDS = 30
FIRST_COUNTDOWN_SECONDS = 5  # a bit longer, so everyone's game page has time to load
COUNTDOWN_SECONDS = 3
BREAK_SECONDS = 5          # pause between rounds to show the scores
# Closing the lobby page and opening the game page disconnects for a moment,
# so a mid-game drop waits this long before that hamster is actually removed.
DISCONNECT_GRACE_SECONDS = 8

START_HEARTS = 3
FAINT_SECONDS = 3
FAINT_PENALTY = 5          # points dropped when a hamster faints

BASE_WIDTH = 60            # hamster width at the start of each round
MAX_WIDTH = 140
GROW_PER_CATCH = 4         # chubbiness!
BASE_SPEED = 320           # units per second when skinny
MIN_SPEED = 140            # units per second when maximum chubby

# Where the table edge is in the kitchen art (y = 200 on the 1600x1000 image).
# Food slides off the table here instead of appearing at the top of the screen.
TABLE_EDGE_Y = 100

# Grandpa's surprise visit (once per round)
GRANDPA_VISIT_SECONDS = 5  # how long he stays (shorter if the round is very short)
GRANDPA_SPEED = 380        # how fast he zips left and right
GRANDPA_MARGIN = 70        # keep him this far from the side walls

# Grandpa's fried chicken: points like a golden seed, plus a speed boost
BOOST_SECONDS = 4
BOOST_MULTIPLIER = 1.5

# name -> points, whether it's bad, and how often it spawns (higher = more often)
ITEM_TYPES = {
    "seed":        {"points": 1,  "bad": False, "weight": 50},
    "cheese":      {"points": 3,  "bad": False, "weight": 14},
    "carrot":      {"points": 3,  "bad": False, "weight": 14},
    "golden_seed": {"points": 10, "bad": False, "weight": 3},
    "fork":        {"points": 0,  "bad": True,  "weight": 8},
    "pepper":      {"points": 0,  "bad": True,  "weight": 6},
    "slipper":     {"points": 0,  "bad": True,  "weight": 5},
    "chicken":     {"points": 10, "bad": False, "weight": 0},   # only grandpa drops this
}

# Hosts change these from the lobby. The numbers above are the defaults.
# (low, high, error message shown if the host picks something outside the range)
SETTING_LIMITS = {
    "rounds": (1, 5, "Rounds must be 1-5."),
    "max_players": (2, 4, "Players must be 2-4."),
    "round_seconds": (10, 120, "Round length must be 10-120 seconds."),
    "countdown_seconds": (1, 20, "Countdown must be 1-20 seconds."),
    "break_seconds": (0, 30, "The break must be 0-30 seconds."),
    "faint_seconds": (1, 15, "Faint time must be 1-15 seconds."),
}

DEFAULT_SETTINGS = {
    "rounds": 3,
    "max_players": 4,
    "round_seconds": ROUND_SECONDS,
    "countdown_seconds": COUNTDOWN_SECONDS,
    "break_seconds": BREAK_SECONDS,
    "faint_seconds": FAINT_SECONDS,
}

# ---------- All the rooms that exist right now ----------
# Kept in the server's memory (not the database) because they change
# 20 times a second. Only the final results go to the database.
rooms = {}                    # room code -> Room
user_rooms = {}               # user id -> room code they're in
rooms_lock = threading.Lock() # the game loop and the socket events both touch rooms


def make_room_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=3)) + str(random.randint(10, 99))
        if code not in rooms:
            return code


class Hamster:
    def __init__(self, user_id, username, color=None, animal=None):
        self.user_id = user_id
        self.username = username
        self.color = color
        self.animal = animal
        self.confirmed = False          # lobby pick is locked in
        self.last_catch_at = -10       # when they last caught something
        self.last_hit_at = -10         # when they last got hit
        self.connected = True
        self.socket_id = None          # which browser tab is playing this hamster
        self.disconnected_at = None    # time.time() when they dropped, or None
        self.moving_left = False
        self.moving_right = False

        # Stats for the whole match
        self.total_score = 0
        self.food_caught = 0
        self.hits_taken = 0
        self.best_round_score = 0

        self.reset_for_round(0, 1)

    def reset_for_round(self, index, player_count):
        # Spread the hamsters out evenly along the floor
        self.x = WORLD_WIDTH * (index + 1) / (player_count + 1)
        self.width = BASE_WIDTH
        self.hearts = START_HEARTS
        self.round_score = 0
        self.fainted_until = 0
        self.boost_until = 0

    def is_fainted(self, now):
        return now < self.fainted_until

    def is_boosted(self, now):
        return now < self.boost_until

    def speed(self, now):
        # The chubbier you are, the slower you go (grandpa's chicken speeds you up)
        chubbiness = (self.width - BASE_WIDTH) / (MAX_WIDTH - BASE_WIDTH)
        speed = BASE_SPEED - (BASE_SPEED - MIN_SPEED) * chubbiness
        if self.is_boosted(now):
            speed *= BOOST_MULTIPLIER
        return speed

    def update(self, dt, now):
        # A player who left isn't steering this hamster (and can't catch).
        if self.is_fainted(now) or not self.connected:
            return
        direction = 0
        if self.moving_left:
            direction -= 1
        if self.moving_right:
            direction += 1
        self.x += direction * self.speed(now) * dt
        # Stay inside the kitchen
        half = self.width / 2
        self.x = max(half, min(WORLD_WIDTH - half, self.x))

    def catch(self, item_type, now):
        self.last_catch_at = now
        self.round_score += ITEM_TYPES[item_type]["points"]
        self.food_caught += 1
        self.width = min(MAX_WIDTH, self.width + GROW_PER_CATCH)
        if item_type == "chicken":
            self.boost_until = now + BOOST_SECONDS

    def get_hit(self, now, faint_seconds=FAINT_SECONDS):
        self.last_hit_at = now
        self.hits_taken += 1
        self.hearts -= 1
        if self.hearts <= 0:
            # Faint! Drop some points, then come back with full hearts
            self.fainted_until = now + faint_seconds
            self.round_score = max(0, self.round_score - FAINT_PENALTY)
            self.hearts = START_HEARTS

    def pose(self, now):
        if self.is_fainted(now):
            return "faint"
        if now - self.last_hit_at < 0.4:
            return "flinch"
        if now - self.last_catch_at < 0.3:
            return "catch"
        return "idle"
        
    def to_dict(self, now):
        return {
            "id": self.user_id,
            "username": self.username,
            "color": self.color,
            "x": round(self.x, 1),
            "width": self.width,
            "hearts": self.hearts,
            "fainted": self.is_fainted(now),
            "connected": self.connected,
            "round_score": self.round_score,
            "total_score": self.total_score,
            "animal": self.animal,
            "pose": self.pose(now),
            "boosted": self.is_boosted(now),
        }


class FallingItem:
    def __init__(self, item_id, item_type, x, speed):
        self.id = item_id
        self.type = item_type
        self.x = x
        self.y = TABLE_EDGE_Y - ITEM_SIZE / 2   # slides off the table edge
        self.speed = speed

    def to_dict(self):
        return {"id": self.id, "type": self.type, "x": round(self.x, 1), "y": round(self.y, 1)}


class Room:
    def __init__(self, code, host_id):
        self.code = code
        self.host_id = host_id
        self.settings = dict(DEFAULT_SETTINGS)
        self.players = {}       # user id -> Hamster

        # status: "lobby" -> "countdown" -> "playing" -> "round_break" -> ... -> "over"
        self.status = "lobby"
        self.round_number = 0
        self.phase_ends_at = 0
        self.round_started_at = 0
        self.started_at = None

        self.items = []
        self.next_item_id = 1
        self.next_spawn_at = 0
        self.departed = []   # usernames removed this tick because they left the match

        # Things that happened this tick (catches, hits, grandpa...). The browser
        # uses these for score popups, banners, and sounds.
        self.events = []

        # Grandpa's visit (planned again at the start of every round)
        self.grandpa_x = None          # None = not on screen
        self.grandpa_dir = 1
        self.grandpa_arrives_at = 0
        self.grandpa_leaves_at = 0
        self.chicken_drop_at = 0
        self.chicken_dropped = False

    # ---------- Lobby ----------
    def is_full(self):
        return len(self.players) >= self.settings["max_players"]

    def add_player(self, user):
        # Animal and color are chosen in the lobby, not copied from the profile.
        self.players[user.id] = Hamster(user.id, user.username)

    def set_character(self, user_id, animal, color, confirm):
        """Update a lobby pick. Confirming locks that animal+color so nobody else can take it.

        Returns an error message, or None.
        """
        hamster = self.players.get(user_id)
        if hamster is None or self.status != "lobby":
            return "You're not in a lobby."

        animal = self._choice(animal, ANIMALS)
        color = self._choice(color, HAMSTER_COLORS)
        if animal is False:
            return "Pick a hamster, cat, or dog."
        if color is False:
            return "That color isn't available."

        if confirm:
            if not animal or not color:
                return "Pick an animal and a color first."
            if self._combo_taken(user_id, animal, color):
                return "That " + color + " " + animal + " is already taken."
            hamster.animal = animal
            hamster.color = color
            hamster.confirmed = True
            return None

        hamster.animal = animal
        hamster.color = color
        hamster.confirmed = False
        return None

    @staticmethod
    def _choice(value, allowed):
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            return False
        value = value.strip().lower()
        if value not in allowed:
            return False
        return value

    def _combo_taken(self, user_id, animal, color):
        for other in self.players.values():
            if other.user_id == user_id or not other.confirmed:
                continue
            if other.animal == animal and other.color == color:
                return True
        return False

    def all_confirmed(self):
        return bool(self.players) and all(
            h.confirmed and h.animal and h.color for h in self.players.values()
        )

    def remove_player(self, user_id):
        self.players.pop(user_id, None)
        if self.host_id == user_id and self.players:
            # Pass the host to whoever is left
            self.host_id = next(iter(self.players))

    def apply_settings(self, data):
        """Apply a host's lobby changes. Returns an error message, or None."""
        data = data or {}
        updates = {}
        for key, (low, high, message) in SETTING_LIMITS.items():
            if key not in data:
                continue
            try:
                value = int(data[key])
            except (TypeError, ValueError):
                return "Those settings don't look right."
            if not low <= value <= high:
                return message
            updates[key] = value
        max_players = updates.get("max_players", self.settings["max_players"])
        if max_players < len(self.players):
            return "There are already more players than that!"
        self.settings.update(updates)
        return None

    def opening_countdown(self):
        # The very first countdown has to be long enough for the game page to load.
        return max(FIRST_COUNTDOWN_SECONDS, self.settings["countdown_seconds"])

    def lobby_dict(self):
        return {
            "code": self.code,
            "host_id": self.host_id,
            "players": [{
                "id": h.user_id,
                "username": h.username,
                "animal": h.animal,
                "color": h.color,
                "hamster_color": h.color,
                "confirmed": h.confirmed,
            } for h in self.players.values()],
            "settings": self.settings,
        }

    # ---------- Match flow ----------
    def start_match(self, now):
        self.started_at = datetime.utcnow()
        self.round_number = 1
        self.status = "countdown"
        self.phase_ends_at = now + self.opening_countdown()
        self._reset_hamsters()

    def _reset_hamsters(self):
        hamsters = list(self.players.values())
        for i, h in enumerate(hamsters):
            h.reset_for_round(i, len(hamsters))

    def mark_disconnected(self, user_id, now, socket_id):
        """The browser dropped. Ignore a stale tab if a newer one already joined."""
        hamster = self.players.get(user_id)
        if hamster is None:
            return False
        if hamster.socket_id and socket_id and hamster.socket_id != socket_id:
            return False
        hamster.connected = False
        hamster.moving_left = False
        hamster.moving_right = False
        hamster.disconnected_at = now
        return True

    def mark_connected(self, user_id, socket_id):
        hamster = self.players.get(user_id)
        if hamster is None:
            return
        hamster.connected = True
        hamster.disconnected_at = None
        hamster.socket_id = socket_id

    def _drop_leavers(self, now):
        """Remove hamsters whose player didn't come back within the grace period."""
        for user_id, hamster in list(self.players.items()):
            if hamster.disconnected_at is None:
                continue
            if now - hamster.disconnected_at < DISCONNECT_GRACE_SECONDS:
                continue
            self.departed.append(hamster.username)
            self.remove_player(user_id)
            if user_rooms.get(user_id) == self.code:
                user_rooms.pop(user_id, None)

    def update(self, now, dt):
        """Moves the game forward by dt seconds.
        Returns "round_over", "game_over", "abandoned", or None."""
        self.departed = []
        self.events = []
        self._drop_leavers(now)
        # Everyone closed the game. Stop the match instead of playing on empty.
        if not self.players:
            self.status = "over"
            return "abandoned"

        if self.status == "countdown":
            if now >= self.phase_ends_at:
                self.status = "playing"
                self.round_started_at = now
                self.phase_ends_at = now + self.settings["round_seconds"]
                self.items = []
                self.next_spawn_at = now + 0.5
                self._plan_grandpa(now)

        elif self.status == "playing":
            for h in self.players.values():
                h.update(dt, now)
            self._spawn_items(now)
            self._update_items(now, dt)
            self._update_grandpa(now, dt)

            if now >= self.phase_ends_at:
                self.items = []
                self.grandpa_x = None
                for h in self.players.values():
                    h.total_score += h.round_score
                    h.best_round_score = max(h.best_round_score, h.round_score)
                    h.round_score = 0   # it's in total_score now (stops the scoreboard counting it twice)
                if self.round_number >= self.settings["rounds"]:
                    self.status = "over"
                    return "game_over"
                self.status = "round_break"
                self.phase_ends_at = now + self.settings["break_seconds"]
                return "round_over"

        elif self.status == "round_break":
            if now >= self.phase_ends_at:
                self.round_number += 1
                self.status = "countdown"
                self.phase_ends_at = now + self.settings["countdown_seconds"]
                self._reset_hamsters()

        return None

    def _spawn_items(self, now):
        if now < self.next_spawn_at:
            return
        # The round gets harder as time goes on: faster items, more often
        progress = min(1.0, (now - self.round_started_at) / self.settings["round_seconds"])
        names = list(ITEM_TYPES)
        weights = [ITEM_TYPES[n]["weight"] for n in names]
        item_type = random.choices(names, weights=weights)[0]
        x = random.uniform(ITEM_SIZE, WORLD_WIDTH - ITEM_SIZE)
        # (Food now falls from the table edge, a shorter drop, so it moves a bit slower)
        speed = random.uniform(130, 180) + 130 * progress

        self.items.append(FallingItem(self.next_item_id, item_type, x, speed))
        self.next_item_id += 1
        self.next_spawn_at = now + (0.7 - 0.4 * progress) / max(1, len(self.players) ** 0.5)

    def _update_items(self, now, dt):
        still_falling = []
        for item in self.items:
            old_y = item.y
            item.y += item.speed * dt

            # Did it just reach mouth height this tick?
            if old_y < FLOOR_Y <= item.y:
                catcher = self._closest_hamster_under(item, now)
                if catcher is not None:
                    if ITEM_TYPES[item.type]["bad"]:
                        score_before = catcher.round_score
                        catcher.get_hit(now, self.settings["faint_seconds"])
                        self.events.append({
                            "type": "hit", "id": catcher.user_id, "x": round(catcher.x, 1),
                            "fainted": catcher.is_fainted(now),
                            "lost": score_before - catcher.round_score,
                        })
                    else:
                        catcher.catch(item.type, now)
                        self.events.append({
                            "type": "catch", "id": catcher.user_id, "x": round(catcher.x, 1),
                            "item": item.type, "points": ITEM_TYPES[item.type]["points"],
                        })
                        if item.type == "chicken":
                            self.events.append({"type": "chicken_caught",
                                                "username": catcher.username})
                    continue  # item is gone

            if item.y < WORLD_HEIGHT + ITEM_SIZE:
                still_falling.append(item)
            elif item.type == "chicken":
                self.events.append({"type": "chicken_missed"})
        self.items = still_falling

    def _closest_hamster_under(self, item, now):
        # If two hamsters are under the same item, the one closest to its center gets it
        best, best_distance = None, None
        for h in self.players.values():
            if h.is_fainted(now) or not h.connected:
                continue
            distance = abs(item.x - h.x)
            if distance <= h.width / 2 + ITEM_SIZE / 4:
                if best is None or distance < best_distance:
                    best, best_distance = h, distance
        return best

    # ---------- Grandpa ----------
    def _plan_grandpa(self, now):
        # Pick a random moment in the middle of the round for his visit
        length = self.settings["round_seconds"]
        visit = min(GRANDPA_VISIT_SECONDS, length * 0.4)
        earliest = length * 0.25
        latest = max(earliest, length - visit - 3)   # leave time for the chicken to land
        self.grandpa_arrives_at = now + random.uniform(earliest, latest)
        self.grandpa_leaves_at = self.grandpa_arrives_at + visit
        self.chicken_drop_at = random.uniform(self.grandpa_arrives_at + visit * 0.2,
                                              self.grandpa_leaves_at - visit * 0.2)
        self.chicken_dropped = False
        self.grandpa_x = None

    def _update_grandpa(self, now, dt):
        # Not his time? Make sure he's hidden.
        if not (self.grandpa_arrives_at <= now < self.grandpa_leaves_at):
            self.grandpa_x = None
            return

        # Just arrived: start somewhere random, heading a random way
        if self.grandpa_x is None:
            self.grandpa_x = random.uniform(GRANDPA_MARGIN + 30, WORLD_WIDTH - GRANDPA_MARGIN - 30)
            self.grandpa_dir = random.choice([-1, 1])
            self.events.append({"type": "grandpa_arrives"})

        # Zip around, turning at the walls and sometimes at random
        self.grandpa_x += self.grandpa_dir * GRANDPA_SPEED * dt
        hit_wall = self.grandpa_x < GRANDPA_MARGIN or self.grandpa_x > WORLD_WIDTH - GRANDPA_MARGIN
        if hit_wall or random.random() < 0.03:
            self.grandpa_dir *= -1
        self.grandpa_x = max(GRANDPA_MARGIN, min(WORLD_WIDTH - GRANDPA_MARGIN, self.grandpa_x))

        # Drop the fried chicken once, from wherever he is right now
        if not self.chicken_dropped and now >= self.chicken_drop_at:
            self.items.append(FallingItem(self.next_item_id, "chicken", self.grandpa_x, 190))
            self.next_item_id += 1
            self.chicken_dropped = True
            self.events.append({"type": "chicken_dropped"})

    # ---------- Sending data ----------
    def state_dict(self, now):
        return {
            "status": self.status,
            "round": self.round_number,
            "total_rounds": self.settings["rounds"],
            "time_left": max(0, round(self.phase_ends_at - now, 1)),
            "hamsters": [h.to_dict(now) for h in self.players.values()],
            "items": [i.to_dict() for i in self.items],
            "grandpa": None if self.grandpa_x is None else {"x": round(self.grandpa_x, 1)},
            "events": self.events,
        }

    def standings(self):
        ranked = sorted(self.players.values(), key=lambda h: h.total_score, reverse=True)
        return [{
            "user_id": h.user_id,
            "username": h.username,
            "animal": h.animal,
            "color": h.color,
            "total_score": h.total_score,
            "food_caught": h.food_caught,
            "hits_taken": h.hits_taken,
            "best_round_score": h.best_round_score,
            "placement": place,
        } for place, h in enumerate(ranked, start=1)]

    def match_result(self):
        # The exact format Teammate B's save_match_result expects (README 7c)
        return {
            "room_code": self.code,
            "rounds": self.settings["rounds"],
            "max_players": self.settings["max_players"],
            "started_at": self.started_at,
            "ended_at": datetime.utcnow(),
            "players": [{k: p[k] for k in ("user_id", "total_score", "food_caught",
                                           "hits_taken", "best_round_score", "placement")}
                        for p in self.standings()],
        }
