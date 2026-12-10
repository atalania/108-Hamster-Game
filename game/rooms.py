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

from models import ANIMALS, HAMSTER_COLORS, utcnow

# ---------- Tuning ----------
WORLD_WIDTH = 800          # the game world is 800 x 500 "units"; the browser scales it
WORLD_HEIGHT = 500
FLOOR_Y = 440              # items that reach this height land in a hamster's mouth (or not)
ITEM_SIZE = 40

TICK_RATE = 20             # game updates per second
ROUND_SECONDS = 15
FIRST_COUNTDOWN_SECONDS = 5  # a bit longer, so everyone's game page has time to load
COUNTDOWN_SECONDS = 3
BREAK_SECONDS = 3          # pause between rounds to show the scores
# Closing the lobby page and opening the game page disconnects for a moment.
# A refresh does too. Longer than this means they left, so their animal is removed.
DISCONNECT_GRACE_SECONDS = 8

START_HEARTS = 3
FAINT_SECONDS = 3
FAINT_PENALTY = 5          # points dropped when a hamster faints

BASE_WIDTH = 60            # hamster width at the start of each round
MAX_WIDTH = 140
GROW_PER_CATCH = 4         # chubbiness!
BASE_SPEED = 320           # units per second when skinny
MIN_SPEED = 140            # units per second when maximum chubby
BODY_OVERLAP = 0.85        # how close two animals can squeeze (1.0 = bodies can't overlap at all)

# Jumping (Space): hop over other animals, or snatch food out of the air
JUMP_VELOCITY = 520        # launch speed, units per second upward (peak height is about 85)
GRAVITY = 1600             # how fast animals fall back down
BOUNCE_VELOCITY = 280      # landing on someone bounces you up this hard...
BOUNCE_SIDE_SPEED = 220    # ...and slides you off their back sideways
MAX_BOUNCES = 3            # after this many bounces in a row, just land (the spacing push sorts it out)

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

# Frenzy: the second half of the final round. "Dinner's served!"
FRENZY_AT = 0.5             # starts halfway through the last round
FRENZY_POINT_MULT = 2       # good food is worth double
FRENZY_SPEED_MULT = 1.55    # food falls faster
FRENZY_SPAWN_MULT = 0.75    # slightly more food (shorter gap between spawns)

# ---------- Abilities ----------
# Each animal has one ability. Cooldowns and these effects all reset every round.
# Hamster "Cheek Pouch": store good catches, then bank them with a bonus.
POUCH_COOLDOWN = 8
POUCH_OPEN_SECONDS = 4
POUCH_MAX_STORED = 3
POUCH_BONUS_POINTS = 1          # extra point per stored item when the pouch closes
POUCH_SPEED_PENALTY = 0.10      # -10% move speed per stored item while the pouch is open

# Cat "Pounce": a short dash. Chubbier cats don't jump as far.
POUNCE_COOLDOWN = 6
POUNCE_DISTANCE = 160           # units traveled at the skinniest width
POUNCE_MIN_DISTANCE = 80        # units traveled at max width
POUNCE_DURATION = 0.25
POUNCE_CATCH_BONUS = 10         # catch zone is this many units wider during the dash
POUNCE_LAND_LOCK = 0.4          # can't move for this long after the dash lands

# Dog "Bark": a slow (never a full freeze) plus a tug on nearby food.
BARK_COOLDOWN = 9
BARK_RADIUS = 140
BARK_RADIUS_DUEL = 180          # a bit wider when only two animals are in the match
BARK_SLOW_SECONDS = 1.2
BARK_SLOW_MULTIPLIER = 0.5      # 50% speed — a slow, not a stun
BARK_NUDGE = 40                 # how far a good item is tugged toward the dog
BARK_LOCK = 0.3                 # the dog can't move for this long after barking

# Shown in the HUD. cooldown must match the constants above.
ABILITIES = {
    "hamster": {"name": "Cheek Pouch", "icon": "👛", "cooldown": POUCH_COOLDOWN},
    "cat": {"name": "Pounce", "icon": "💨", "cooldown": POUNCE_COOLDOWN},
    "dog": {"name": "Bark", "icon": "📣", "cooldown": BARK_COOLDOWN},
}

# ---------- Bots ----------
MAX_BOTS = 3
BOT_DIFFICULTIES = ("easy", "normal", "hard")
BOT_NAMES = ("Bot Biscuit", "Bot Mochi", "Bot Peanut", "Bot Waffles")
# think_every: seconds between decisions (the bot keeps steering toward the
# chosen target every tick, so it doesn't run past the snack).
# ignore_bad: chance to not notice a dangerous item this decision.
# ability_chance: chance to actually use the ability when the moment is good.
# aim_error: how many units off the bot's idea of the landing spot can be.
BOT_TUNING = {
    "easy":   {"think_every": 0.5,  "ignore_bad": 0.40, "ability_chance": 0.25, "aim_error": 40, "jump_chance": 0.4},
    "normal": {"think_every": 0.25, "ignore_bad": 0.15, "ability_chance": 0.60, "aim_error": 20, "jump_chance": 0.8},
    "hard":   {"think_every": 0.1,  "ignore_bad": 0.0,  "ability_chance": 1.0,  "aim_error": 5,  "jump_chance": 1.0},
}
BOT_STEER_DEADZONE = 8          # close enough to a snack: stop, so the bot doesn't jitter
BOT_REACH_SLACK = 0.05          # seconds of wiggle room when judging "can I get there?"
BOT_DODGE_MARGIN = 0.35         # start dodging this early, so there's time to step aside
BOT_DODGE_CLEAR = 6             # extra units past the catch zone before a dodge counts as done
BOT_RISK_POINTS = 10            # golden seed / chicken are worth eating a risky landing
BOT_PRIZE_BONUS = 2             # score multiplier so those two get picked first
BOT_UNREACHABLE_FACTOR = 0.15   # still considered, but only if nothing else is catchable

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
# Worked out once here, instead of on every spawn
SPAWN_NAMES = list(ITEM_TYPES)
SPAWN_WEIGHTS = [ITEM_TYPES[name]["weight"] for name in SPAWN_NAMES]

# Hosts change these from the lobby. The numbers above are the defaults.
# (low, high, error message shown if the host picks something outside the range)
SETTING_LIMITS = {
    "rounds": (1, 5, "Rounds must be 1-5."),
    "max_players": (2, 4, "Players must be 2-4."),
    "round_seconds": (10, 120, "Round length must be 10-120 seconds."),
    "countdown_seconds": (1, 20, "Countdown must be 1-20 seconds."),
    "break_seconds": (0, 30, "The break must be 0-30 seconds."),
    "faint_seconds": (1, 15, "Faint time must be 1-15 seconds."),
    "bots": (0, MAX_BOTS, "Bots must be 0-3."),
}

DEFAULT_SETTINGS = {
    "rounds": 3,
    "max_players": 4,
    "round_seconds": ROUND_SECONDS,
    "countdown_seconds": COUNTDOWN_SECONDS,
    "break_seconds": BREAK_SECONDS,
    "faint_seconds": FAINT_SECONDS,
    "bots": 0,
    "bot_difficulty": "normal",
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
    def __init__(self, user_id, username, color=None, animal=None, is_bot=False):
        self.user_id = user_id
        self.username = username
        self.color = color
        self.animal = animal
        self.is_bot = is_bot
        self.confirmed = False          # lobby pick is locked in
        self.last_catch_at = -10       # when they last caught something
        self.last_hit_at = -10         # when they last got hit
        self.connected = True
        self.socket_id = None          # which browser tab is playing this hamster
        self.disconnected_at = None    # time.time() when they dropped, or None
        self.last_input_seq = 0        # last input/jump number this browser sent
        self.moving_left = False
        self.moving_right = False
        self.facing = 1                # 1 = right, -1 = left. Pounce uses the last direction.

        # Stats for the whole match
        self.total_score = 0
        self.food_caught = 0
        self.hits_taken = 0
        self.best_round_score = 0

        # Position, hearts, abilities, jumping, and the bot brain all start in here.
        self.reset_for_round(0, 1)

    def reset_for_round(self, index, player_count):
        # Spread the hamsters out evenly along the floor
        self.x = WORLD_WIDTH * (index + 1) / (player_count + 1)
        self.width = BASE_WIDTH
        self.hearts = START_HEARTS
        self.round_score = 0
        self.fainted_until = 0
        self.boost_until = 0
        self.moving_left = False
        self.moving_right = False
        self.facing = 1
        # Abilities start ready, and nothing carries over from the last round.
        self.ability_ready_at = 0
        self.move_lock_until = 0
        self.pouch_open_until = 0
        self.stored = []               # (item type, points) sitting in an open cheek pouch
        self.protected_score = 0       # pouch points already banked; faint can't take these
        self.dash_until = 0
        self.dash_dir = 1
        self.dash_speed = 0
        self.dash_remaining = 0
        self.dash_grace_until = 0      # the landing tick still counts as "in the dash" for catches
        self.slow_until = 0
        # Jumping
        self.height = 0                # how far above the floor (0 = standing on the floor)
        self.prev_height = 0           # height at the start of this tick (for catching mid-air)
        self.vy = 0                    # upward speed
        self.bounce_vx = 0             # sideways slide while bouncing off someone's back
        self.bounces = 0               # bounces in a row
        self.just_landed = False
        # Bot brain. Humans leave these alone.
        self.bot_jump_check_at = 0
        self.bot_next_think = 0
        self.bot_target_id = None
        self.bot_mode = "idle"         # "chase", "dodge", or "idle"
        self.bot_threat_x = None
        self.bot_item_error = {}       # item id -> how far off this bot thinks it will land

    def is_fainted(self, now):
        return now < self.fainted_until

    def is_boosted(self, now):
        return now < self.boost_until

    def pouch_is_open(self, now):
        return now < self.pouch_open_until

    def is_slowed(self, now):
        return now < self.slow_until

    def is_dashing(self, now):
        # dash_grace_until keeps the wider catch zone for the tick the dash ends.
        if self.dash_remaining > 0 and now < self.dash_until:
            return True
        return self.dash_grace_until > 0 and now <= self.dash_grace_until

    def is_airborne(self):
        return self.height > 0 or self.vy > 0

    def jump(self, now):
        # Only from the floor, and not while fainted, away, pouncing, or locked after an ability
        if (self.is_airborne() or self.is_fainted(now) or not self.connected
                or self.is_dashing(now) or now < self.move_lock_until):
            return False
        self.vy = JUMP_VELOCITY
        self.bounces = 0
        self.bounce_vx = 0
        return True

    def _update_vertical(self, dt):
        # Gravity. Runs even while fainted or away, so nobody stays stuck in the air.
        self.prev_height = self.height
        self.just_landed = False
        if not self.is_airborne():
            return
        self.vy -= GRAVITY * dt
        self.height += self.vy * dt
        # Sliding off someone's back after a bounce
        self.x += self.bounce_vx * dt
        half = self.width / 2
        self.x = max(half, min(WORLD_WIDTH - half, self.x))
        if self.height <= 0:
            self.height = 0
            self.vy = 0
            self.just_landed = True   # the Room checks whether we landed on someone

    def speed(self, now):
        # The chubbier you are, the slower you go (grandpa's chicken speeds you up)
        chubbiness = (self.width - BASE_WIDTH) / (MAX_WIDTH - BASE_WIDTH)
        speed = BASE_SPEED - (BASE_SPEED - MIN_SPEED) * chubbiness
        if self.is_boosted(now):
            speed *= BOOST_MULTIPLIER
        if self.is_slowed(now):
            speed *= BARK_SLOW_MULTIPLIER
        # Cheek pouch: each stored snack weighs the hamster down, but only while it's open.
        if self.pouch_is_open(now) and self.stored:
            speed *= max(0.1, 1 - POUCH_SPEED_PENALTY * len(self.stored))
        return speed

    def pounce_distance(self):
        span = MAX_WIDTH - BASE_WIDTH
        chubbiness = 0 if span <= 0 else (self.width - BASE_WIDTH) / span
        chubbiness = max(0.0, min(1.0, chubbiness))
        return POUNCE_DISTANCE - (POUNCE_DISTANCE - POUNCE_MIN_DISTANCE) * chubbiness

    def catch_reach(self, now):
        # Half the body, plus a quarter of the item, plus a bonus while pouncing.
        extra = POUNCE_CATCH_BONUS if self.is_dashing(now) else 0
        return self.width / 2 + ITEM_SIZE / 4 + extra

    def update(self, dt, now):
        self._update_vertical(dt)

        # Remember the last direction even during a dash or a lock, for the next pounce.
        if self.moving_left and not self.moving_right:
            self.facing = -1
        elif self.moving_right and not self.moving_left:
            self.facing = 1

        # A player who left isn't steering this hamster (and can't catch).
        # If their dash already ran out, drop it quietly so coming back doesn't
        # add a brand-new landing lock.
        if self.is_fainted(now) or not self.connected:
            if self.dash_remaining > 0 and now >= self.dash_until:
                self.dash_remaining = 0
                self.dash_until = 0
                self.dash_speed = 0
            return

        if self.dash_remaining > 0 and self.dash_until > 0:
            # Time's up: cover whatever distance is left, then land.
            step = self.dash_remaining if now >= self.dash_until else min(self.dash_remaining, self.dash_speed * dt)
            self.x += self.dash_dir * step
            self.dash_remaining -= step
            half = self.width / 2
            self.x = max(half, min(WORLD_WIDTH - half, self.x))
            at_wall = ((self.dash_dir < 0 and self.x <= half) or
                       (self.dash_dir > 0 and self.x >= WORLD_WIDTH - half))
            if self.dash_remaining <= 0.001 or at_wall or now >= self.dash_until:
                self._finish_dash(now)
            return

        if now < self.move_lock_until:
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

    def _finish_dash(self, now):
        self.dash_remaining = 0
        self.dash_until = 0
        self.dash_speed = 0
        self.dash_grace_until = now
        self.move_lock_until = now + POUNCE_LAND_LOCK

    def cancel_dash(self):
        # A bark knocks the cat out of the dash. That isn't a landing, so no lock.
        self.dash_remaining = 0
        self.dash_until = 0
        self.dash_speed = 0
        self.dash_grace_until = 0

    def _clamp_x(self):
        # Stay inside the kitchen. Also needed after growing: an animal pressed
        # against a wall would otherwise poke through it until it next moved.
        half = self.width / 2
        self.x = max(half, min(WORLD_WIDTH - half, self.x))

    def catch(self, item_type, now, points=None):
        self.last_catch_at = now
        if points is None:
            points = ITEM_TYPES[item_type]["points"]
        self.round_score += points
        self.food_caught += 1
        self.width = min(MAX_WIDTH, self.width + GROW_PER_CATCH)
        self._clamp_x()
        if item_type == "chicken":
            self.boost_until = now + BOOST_SECONDS

    def try_store(self, item_type, now, points=None):
        """Cheek Pouch: hold a good item instead of scoring it. Returns True if it was stored.

        Points are locked in now. Banking later only adds the bonus, so a frenzy
        that starts afterwards can't double a snack that was already caught.
        """
        if self.animal != "hamster" or not self.pouch_is_open(now):
            return False
        if len(self.stored) >= POUCH_MAX_STORED:
            return False
        if points is None:
            points = ITEM_TYPES[item_type]["points"]
        self.stored.append((item_type, points))
        self.last_catch_at = now
        self.food_caught += 1
        self.width = min(MAX_WIDTH, self.width + GROW_PER_CATCH)
        self._clamp_x()
        if item_type == "chicken":
            self.boost_until = now + BOOST_SECONDS
        return True

    def bank_pouch(self):
        """Turn stored snacks into points. Returns (count, points) or (0, 0)."""
        if not self.stored:
            self.pouch_open_until = 0
            return 0, 0
        points = 0
        for _item_type, caught_points in self.stored:
            points += caught_points + POUCH_BONUS_POINTS
        count = len(self.stored)
        self.stored = []
        self.pouch_open_until = 0
        self.round_score += points
        # These points stay safe from the faint penalty for the rest of the round.
        self.protected_score += points
        return count, points

    def get_hit(self, now, faint_seconds=FAINT_SECONDS):
        self.last_hit_at = now
        self.hits_taken += 1
        self.hearts -= 1
        if self.hearts <= 0:
            # Faint! Drop some points, then come back with full hearts.
            # Points that came out of the cheek pouch are protected.
            self.fainted_until = now + faint_seconds
            unprotected = max(0, self.round_score - self.protected_score)
            self.round_score -= min(FAINT_PENALTY, unprotected)
            self.hearts = START_HEARTS
            # A faint ends a pounce and a bounce-slide. Leave the held keys
            # alone so the player keeps walking once they get back up.
            self.cancel_dash()
            self.bounce_vx = 0

    def use_ability(self, now, room):
        """Try to use this animal's ability. Returns True if it actually fired."""
        if room.status != "playing":
            return False
        if self.is_fainted(now) or not self.connected or not self.animal:
            return False
        if now < self.ability_ready_at:
            return False
        if self.animal == "hamster":
            return self._use_pouch(now, room)
        if self.animal == "cat":
            return self._use_pounce(now, room)
        if self.animal == "dog":
            return self._use_bark(now, room)
        return False

    def _use_pouch(self, now, room):
        self.ability_ready_at = now + POUCH_COOLDOWN
        self.pouch_open_until = now + POUCH_OPEN_SECONDS
        room.events.append({
            "type": "pouch_open", "id": self.user_id, "x": round(self.x, 1),
        })
        return True

    def _use_pounce(self, now, room):
        self.ability_ready_at = now + POUNCE_COOLDOWN
        distance = self.pounce_distance()
        self.dash_until = now + POUNCE_DURATION
        self.dash_dir = self.facing if self.facing in (-1, 1) else 1
        self.dash_speed = distance / POUNCE_DURATION
        self.dash_remaining = distance
        self.dash_grace_until = 0
        room.events.append({
            "type": "pounce", "id": self.user_id, "x": round(self.x, 1), "dir": self.dash_dir,
        })
        return True

    def _use_bark(self, now, room):
        self.ability_ready_at = now + BARK_COOLDOWN
        self.move_lock_until = now + BARK_LOCK
        # One opponent is a long way off in an 800-wide kitchen, so duels bark a bit wider.
        radius = BARK_RADIUS_DUEL if len(room.players) <= 2 else BARK_RADIUS
        room.events.append({
            "type": "bark", "id": self.user_id, "x": round(self.x, 1), "radius": radius,
        })
        for other in room.players.values():
            if other.user_id == self.user_id:
                continue
            if abs(other.x - self.x) > radius:
                continue
            other.slow_until = now + BARK_SLOW_SECONDS
            room.events.append({
                "type": "slowed", "id": other.user_id, "x": round(other.x, 1),
            })
            # Bark pops one snack out of an open cheek pouch...
            if other.pouch_is_open(now) and other.stored:
                other.stored.pop()
                room.events.append({
                    "type": "pouch_drop", "id": other.user_id, "x": round(other.x, 1),
                })
            # ...and knocks a pouncing cat out of its dash.
            if other.is_dashing(now):
                other.cancel_dash()
        for item in room.items:
            if ITEM_TYPES[item.type]["bad"] or item.y >= FLOOR_Y:
                continue
            if abs(item.x - self.x) > radius:
                continue
            if item.x < self.x:
                item.x = min(self.x, item.x + BARK_NUDGE)
            elif item.x > self.x:
                item.x = max(self.x, item.x - BARK_NUDGE)
            item.x = max(ITEM_SIZE, min(WORLD_WIDTH - ITEM_SIZE, item.x))
        return True

    def pose(self, now):
        if self.is_fainted(now):
            return "faint"
        if now - self.last_hit_at < 0.4:
            return "flinch"
        if now - self.last_catch_at < 0.3:
            return "catch"
        return "idle"
        
    def roster_dict(self):
        # Things that don't change during a match. Sent once (see Room.roster),
        # not 20 times a second inside every "state" message.
        ability = ABILITIES.get(self.animal)
        return {
            "id": self.user_id,
            "username": self.username,
            "color": self.color,
            "animal": self.animal,
            "is_bot": self.is_bot,
            "ability_name": ability["name"] if ability else "",
            "ability_icon": ability["icon"] if ability else "",
            "cooldown_total": ability["cooldown"] if ability else 0,
        }

    def to_dict(self, now):
        # Only what changes from tick to tick. game.js adds the roster_dict() fields back in.
        cooldown_left = max(0.0, self.ability_ready_at - now)
        return {
            "id": self.user_id,
            "x": round(self.x, 1),
            "width": self.width,
            "hearts": self.hearts,
            "fainted": self.is_fainted(now),
            "connected": self.connected,
            "round_score": self.round_score,
            "total_score": self.total_score,
            "pose": self.pose(now),
            "boosted": self.is_boosted(now),
            "facing": self.facing,
            "pouch_open": self.pouch_is_open(now),
            "stored": len(self.stored),
            "dashing": self.is_dashing(now),
            "slowed": self.is_slowed(now),
            "height": round(self.height, 1),
            "vy": round(self.vy, 1),
            "speed": round(self.speed(now), 1),
            "locked": now < self.move_lock_until,
            "input_seq": self.last_input_seq,
            "cooldown_left": round(cooldown_left, 2),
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
        # Humans moving from the results screen back to this same lobby. A disconnect
        # in that moment keeps their seat (and their animal) instead of removing them.
        self.holding_seats = set()
        # User ids who clicked Rematch while someone else was still the host.
        self.rematch_requests = set()
        # Set when the host is removed outside the lobby, so the podium can say so.
        self.former_host_name = None
        self.pending_host_left = None

        # status: "lobby" -> "countdown" -> "playing" -> "round_break" -> ... -> "over"
        self.status = "lobby"
        self.round_number = 0
        self.phase_ends_at = 0
        self.round_started_at = 0
        self.started_at = None

        self.items = []
        self._item_index = {}   # item id -> item, rebuilt each tick for the bots
        self.next_item_id = 1
        self.next_spawn_at = 0
        self.departed = []   # usernames removed this tick because they left the match
        self.ability_requests = []   # user ids who pressed the ability button since the last tick
        self.jump_requests = []      # user ids who pressed jump since the last tick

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

        # Frenzy is only the second half of the final round
        self.frenzy = False

    # ---------- Lobby ----------
    def human_count(self):
        return sum(1 for h in self.players.values() if not h.is_bot)

    def is_full(self):
        # A joining human can take a bot's spot, so only real players fill the room.
        return self.human_count() >= self.settings["max_players"]

    def add_player(self, user):
        """Add a human, dropping one bot if that's the only open spot.

        Returns the hamster, or None when the room is already full of humans.
        """
        # Animal and color are chosen in the lobby, not copied from the profile.
        existing = self.players.get(user.id)
        if existing is not None:
            return existing
        # A bot can give up its spot. Never kick one if the humans already fill
        # the room, and never add a human past max_players.
        while len(self.players) >= self.settings["max_players"]:
            if self.human_count() >= self.settings["max_players"]:
                return None
            if not self._remove_one_bot():
                return None
        hamster = Hamster(user.id, user.username)
        self.players[user.id] = hamster
        return hamster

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
            # Bots don't block a human. If a human takes the bot's combo, the bot re-picks.
            if self._combo_taken(user_id, animal, color, ignore_bots=True):
                return "That " + color + " " + animal + " is already taken."
            hamster.animal = animal
            hamster.color = color
            hamster.confirmed = True
            self._repick_bots_with_combo(animal, color)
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

    def _combo_taken(self, user_id, animal, color, ignore_bots=False):
        for other in self.players.values():
            if other.user_id == user_id or not other.confirmed:
                continue
            if ignore_bots and other.is_bot:
                continue
            if other.animal == animal and other.color == color:
                return True
        return False

    def all_confirmed(self):
        # Bots are always confirmed, but they don't count. A human still has to lock in.
        humans = [h for h in self.players.values() if not h.is_bot]
        return bool(humans) and all(h.confirmed and h.animal and h.color for h in humans)

    def _replacement_host(self):
        """The next human who should host. Someone still connected goes first."""
        humans = [hamster for hamster in self.players.values() if not hamster.is_bot]
        for hamster in humans:
            if hamster.connected:
                return hamster
        return humans[0] if humans else None

    def remove_player(self, user_id):
        hamster = self.players.pop(user_id, None)
        self.holding_seats.discard(user_id)
        self.rematch_requests.discard(user_id)
        if hamster is None or self.host_id != user_id:
            return
        replacement = self._replacement_host()
        if replacement is None:
            return
        # Pass the host to a human. A bot never hosts.
        self.host_id = replacement.user_id
        if self.status == "lobby":
            return
        self.former_host_name = hamster.username
        if self.status == "over":
            self.pending_host_left = {
                "host_id": replacement.user_id,
                "left_username": hamster.username,
            }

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
        if "bot_difficulty" in data:
            value = data["bot_difficulty"]
            if not isinstance(value, str):
                return "Those settings don't look right."
            value = value.strip().lower()
            if value not in BOT_DIFFICULTIES:
                return "Bot difficulty must be easy, normal, or hard."
            updates["bot_difficulty"] = value

        new_settings = dict(self.settings)
        new_settings.update(updates)
        humans = self.human_count()
        if new_settings["max_players"] < humans:
            return "There are already more players than that!"
        if humans + new_settings["bots"] > new_settings["max_players"]:
            return "Humans plus bots can't be more than the max players."
        self.settings.update(updates)
        self._sync_bots()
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
                "is_bot": h.is_bot,
                "connected": h.connected,
            } for h in self.players.values()],
            "settings": self.settings,
        }

    # ---------- Match flow ----------
    def start_match(self, now):
        self.started_at = utcnow()
        # Seats held for the rematch trip are done with. Anyone still away is
        # handled by the normal grace period in _drop_leavers from here on.
        self.holding_seats = set()
        self.round_number = 1
        self.status = "countdown"
        self.phase_ends_at = now + self.opening_countdown()
        self._reset_hamsters()

    def reset_for_next_lobby(self):
        """Match is over. Keep this room's players, bots, and settings for another game.

        Animals and colors stay locked in, so the host can start again without everyone
        re-picking. Scores and round state start clean.
        """
        self.status = "lobby"
        self.round_number = 0
        self.phase_ends_at = 0
        self.round_started_at = 0
        self.started_at = None
        self.items = []
        self.next_spawn_at = 0
        self.departed = []
        self.ability_requests = []
        self.jump_requests = []
        self.events = []
        self.grandpa_x = None
        self.grandpa_dir = 1
        self.grandpa_arrives_at = 0
        self.grandpa_leaves_at = 0
        self.chicken_drop_at = 0
        self.chicken_dropped = False
        self.frenzy = False
        self.holding_seats = set()
        self.rematch_requests = set()
        self.former_host_name = None
        self.pending_host_left = None
        for hamster in self.players.values():
            hamster.total_score = 0
            hamster.food_caught = 0
            hamster.hits_taken = 0
            hamster.best_round_score = 0
            hamster.last_catch_at = -10
            hamster.last_hit_at = -10
            hamster.moving_left = False
            hamster.moving_right = False
            hamster.reset_for_round(0, 1)

    def _reset_hamsters(self):
        hamsters = list(self.players.values())
        for i, h in enumerate(hamsters):
            h.reset_for_round(i, len(hamsters))

    def mark_disconnected(self, user_id, now, socket_id):
        """The browser dropped. Ignore a stale tab if a newer one already joined."""
        hamster = self.players.get(user_id)
        if hamster is None or hamster.is_bot:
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
        # A reloaded page starts its input numbers over. Clearing this here
        # means the new page's first jump isn't treated as already confirmed.
        hamster.last_input_seq = 0

    def _drop_leavers(self, now):
        """Remove hamsters whose player didn't come back within the grace period."""
        for user_id, hamster in list(self.players.items()):
            if hamster.is_bot or hamster.disconnected_at is None:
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
        # Presses from the browser. use_ability itself ignores anything outside "playing".
        self._apply_ability_requests(now)
        # Every human left. Bots don't keep a match alive on their own.
        if self.human_count() == 0:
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
            self._bank_pouches(now)
            self._update_bots(now)
            for h in self.players.values():
                h.update(dt, now)
            self._handle_landings(now)
            self._separate_hamsters(now)
            self._update_frenzy(now)
            self._spawn_items(now)
            self._update_items(now, dt)
            self._update_grandpa(now, dt)

            if now >= self.phase_ends_at:
                # Snacks still in a pouch were caught this round, so bank them before scoring.
                self._bank_pouches(now, force=True)
                self.items = []
                self.grandpa_x = None
                self.frenzy = False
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
        item_type = random.choices(SPAWN_NAMES, weights=SPAWN_WEIGHTS)[0]
        x = random.uniform(ITEM_SIZE, WORLD_WIDTH - ITEM_SIZE)
        # (Food now falls from the table edge, a shorter drop, so it moves a bit slower)
        speed = random.uniform(130, 180) + 130 * progress
        gap = (0.7 - 0.4 * progress) / max(1, len(self.players) ** 0.5)
        if self.frenzy:
            speed *= FRENZY_SPEED_MULT
            gap *= FRENZY_SPAWN_MULT

        self.items.append(FallingItem(self.next_item_id, item_type, x, speed))
        self.next_item_id += 1
        self.next_spawn_at = now + gap

    def _update_items(self, now, dt):
        still_falling = []
        for item in self.items:
            old_y = item.y
            item.y += item.speed * dt

            # Did it just reach someone's mouth this tick? (Jumping mouths are higher up.)
            catcher = self._catcher_for(item, old_y, now)
            if catcher is not None:
                if ITEM_TYPES[item.type]["bad"]:
                    score_before = catcher.round_score
                    catcher.get_hit(now, self.settings["faint_seconds"])
                    self.events.append({
                        "type": "hit", "id": catcher.user_id, "x": round(catcher.x, 1),
                        "fainted": catcher.is_fainted(now),
                        "lost": score_before - catcher.round_score,
                    })
                elif catcher.try_store(item.type, now, self._points_for(item.type)):
                    self.events.append({
                        "type": "store", "id": catcher.user_id, "x": round(catcher.x, 1),
                        "item": item.type, "stored": len(catcher.stored),
                    })
                    if item.type == "chicken":
                        self.events.append({"type": "chicken_caught",
                                            "username": catcher.username})
                else:
                    points = self._points_for(item.type)
                    catcher.catch(item.type, now, points)
                    self.events.append({
                        "type": "catch", "id": catcher.user_id, "x": round(catcher.x, 1),
                        "item": item.type, "points": points,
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

    def _separate_hamsters(self, now):
        # Animals can't stand on top of each other: push overlapping pairs apart,
        # so it's always clear who is closest to a falling snack.
        # Fainted, disconnected, jumping, and pouncing animals pass through everyone
        # (a pounce is still a way to snatch a snack out of a crowd).
        standing = [h for h in self.players.values()
                    if not h.is_fainted(now) and h.connected and not h.is_dashing(now)
                    and not h.is_airborne()]
        # A few passes per tick, so a pile-up against a wall sorts itself out quickly
        for _ in range(3):
            standing.sort(key=lambda h: h.x)
            for left, right in zip(standing, standing[1:]):
                min_gap = (left.width + right.width) / 2 * BODY_OVERLAP
                gap = right.x - left.x
                if gap < min_gap:
                    push = (min_gap - gap) / 2   # each one moves half the distance
                    left.x -= push
                    right.x += push
            # Keep everyone inside the kitchen walls
            for h in standing:
                half = h.width / 2
                h.x = max(half, min(WORLD_WIDTH - half, h.x))

    def _catcher_for(self, item, old_y, now):
        # Who does this item land in this tick? Each animal's mouth is at FLOOR_Y,
        # minus how high it's jumping. The item counts if it reached that mouth this
        # tick (also when a jumping mouth rises up into it).
        # The highest mouth gets it first; if tied, the one closest to the item's center.
        best, best_key = None, None
        for h in self.players.values():
            if h.is_fainted(now) or not h.connected:
                continue
            mouth_before = FLOOR_Y - h.prev_height
            mouth_now = FLOOR_Y - h.height
            if not (old_y < mouth_before and item.y >= mouth_now):
                continue
            distance = abs(item.x - h.x)
            if distance > h.catch_reach(now):
                continue
            key = (mouth_now, distance)
            if best is None or key < best_key:
                best, best_key = h, key
        return best

    def _handle_landings(self, now):
        # Landed on top of another animal? Bounce back up and slide off their back.
        for h in self.players.values():
            if not h.just_landed:
                continue
            under = None
            for other in self.players.values():
                if (other is h or other.is_airborne() or other.is_fainted(now)
                        or not other.connected):
                    continue
                min_gap = (h.width + other.width) / 2 * BODY_OVERLAP
                if abs(h.x - other.x) < min_gap:
                    under = other
                    break
            if under is None or h.bounces >= MAX_BOUNCES:
                h.bounces = 0
                h.bounce_vx = 0
                continue
            # Slide away from the middle of whoever we landed on
            if h.x > under.x:
                side = 1
            elif h.x < under.x:
                side = -1
            else:
                side = h.facing
            h.vy = BOUNCE_VELOCITY
            h.bounce_vx = side * BOUNCE_SIDE_SPEED
            h.bounces += 1
            self.events.append({"type": "bounce", "id": h.user_id, "x": round(h.x, 1),
                                "under": under.user_id})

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

    # ---------- Frenzy ----------
    def _points_for(self, item_type):
        points = ITEM_TYPES[item_type]["points"]
        if self.frenzy:
            points *= FRENZY_POINT_MULT
        return points

    def _update_frenzy(self, now):
        # Only the final round, and only once it is halfway over.
        if self.frenzy or self.round_number < self.settings["rounds"]:
            return
        length = self.settings["round_seconds"]
        if length <= 0:
            return
        if (now - self.round_started_at) / length < FRENZY_AT:
            return
        self.frenzy = True
        for item in self.items:
            item.speed *= FRENZY_SPEED_MULT
        wait = self.next_spawn_at - now
        if wait > 0:
            self.next_spawn_at = now + wait * FRENZY_SPAWN_MULT
        self.events.append({"type": "frenzy_start"})

    def request_ability(self, user_id):
        # The button press arrives between ticks. Apply it on the next update so
        # the popup/sound event isn't wiped when the tick starts.
        if user_id not in self.ability_requests:
            self.ability_requests.append(user_id)

    def request_jump(self, user_id):
        if user_id not in self.jump_requests:
            self.jump_requests.append(user_id)

    def _apply_ability_requests(self, now):
        # Countdown presses are kept so they fire on the first playing tick.
        # A press during the score break should not go off next round.
        if self.status != "playing":
            if self.status != "countdown":
                self.ability_requests = []
            self.jump_requests = []   # a jump pressed during the countdown shouldn't fire later
            return
        for user_id in self.jump_requests:
            hamster = self.players.get(user_id)
            if hamster is not None and not hamster.is_bot and hamster.jump(now):
                self.events.append({"type": "jump", "id": user_id, "x": round(hamster.x, 1)})
        self.jump_requests = []
        requested = self.ability_requests
        self.ability_requests = []
        for user_id in requested:
            hamster = self.players.get(user_id)
            if hamster is not None and not hamster.is_bot:
                hamster.use_ability(now, self)

    # ---------- Cheek pouches ----------
    def _bank_pouches(self, now, force=False):
        for hamster in self.players.values():
            if hamster.animal != "hamster":
                continue
            open_until = hamster.pouch_open_until
            if not force and (open_until == 0 or now < open_until):
                continue
            count, points = hamster.bank_pouch()
            if count:
                self.events.append({
                    "type": "pouch_bank", "id": hamster.user_id, "x": round(hamster.x, 1),
                    "count": count, "points": points,
                })

    # ---------- Bots ----------
    def _remove_one_bot(self):
        for user_id, hamster in list(self.players.items()):
            if not hamster.is_bot:
                continue
            self.players.pop(user_id, None)
            # Drop the setting too, so the next lobby refresh doesn't put the bot back.
            self.settings["bots"] = max(0, self.settings["bots"] - 1)
            return True
        return False

    def _sync_bots(self):
        """Add or remove bots so the room matches the host's setting."""
        room_for = self.settings["max_players"] - self.human_count()
        wanted = max(0, min(self.settings["bots"], room_for, MAX_BOTS))
        self.settings["bots"] = wanted
        bots = [h for h in self.players.values() if h.is_bot]
        while len(bots) > wanted:
            bot = bots.pop()
            self.players.pop(bot.user_id, None)
        while len(bots) < wanted:
            bot = self._make_bot()
            if bot is None:
                break
            bots.append(bot)
        self.settings["bots"] = len(bots)

    def _make_bot(self):
        bot_id = None
        for number in range(1, MAX_BOTS + 1):
            if -number not in self.players:
                bot_id = -number
                break
        if bot_id is None:
            return None
        used_names = {h.username for h in self.players.values()}
        name = next((n for n in BOT_NAMES if n not in used_names), "Bot " + str(-bot_id))
        animal, color = self._pick_bot_combo()
        bot = Hamster(bot_id, name, color=color, animal=animal, is_bot=True)
        bot.confirmed = True
        self.players[bot_id] = bot
        return bot

    def _pick_bot_combo(self, except_id=None):
        taken = set()
        for hamster in self.players.values():
            if hamster.user_id == except_id or not hamster.confirmed:
                continue
            if hamster.animal and hamster.color:
                taken.add((hamster.animal, hamster.color))
        free = [(animal, color) for animal in ANIMALS for color in HAMSTER_COLORS
                if (animal, color) not in taken]
        if not free:
            return "hamster", next(iter(HAMSTER_COLORS))
        return random.choice(free)

    def _repick_bots_with_combo(self, animal, color):
        for hamster in self.players.values():
            if not hamster.is_bot:
                continue
            if hamster.animal == animal and hamster.color == color:
                hamster.animal, hamster.color = self._pick_bot_combo(except_id=hamster.user_id)

    def _update_bots(self, now):
        tuning = BOT_TUNING.get(self.settings.get("bot_difficulty", "normal"), BOT_TUNING["normal"])
        # Bots look items up by id several times a tick. Items don't change
        # until after the bots have moved, so one lookup table covers the tick.
        self._item_index = {item.id: item for item in self.items}
        for hamster in self.players.values():
            if not hamster.is_bot:
                continue
            if hamster.is_fainted(now) or not hamster.connected:
                hamster.moving_left = False
                hamster.moving_right = False
                continue
            # Decisions (target, dodge, ability) happen on a timer. Steering toward
            # the locked target happens every tick so the bot can stop when it arrives.
            if now >= hamster.bot_next_think:
                hamster.bot_next_think = now + tuning["think_every"]
                self._bot_decide(hamster, now, tuning)
            self._bot_apply_move(hamster, now, tuning)
            self._bot_maybe_jump(hamster, now, tuning)

    def _bot_maybe_jump(self, hamster, now, tuning):
        # Jump over whoever is standing between the bot and where it wants to go.
        if hamster.is_airborne() or now < hamster.bot_jump_check_at:
            return
        if hamster.moving_right == hamster.moving_left:
            return   # not trying to go anywhere
        direction = 1 if hamster.moving_right else -1
        target = self._item_by_id(hamster.bot_target_id)
        for other in self.players.values():
            if (other is hamster or other.is_airborne() or other.is_fainted(now)
                    or not other.connected):
                continue
            ahead = (other.x - hamster.x) * direction
            min_gap = (hamster.width + other.width) / 2 * BODY_OVERLAP
            if not 0 < ahead < min_gap + 15:
                continue
            # Chasing: only jump if the snack is past them. Dodging: always get over them.
            if hamster.bot_mode == "chase" and target is not None:
                if (target.x - other.x) * direction <= 0:
                    continue
            hamster.bot_jump_check_at = now + 0.4   # don't re-roll every single tick
            if random.random() < tuning.get("jump_chance", 0.8) and hamster.jump(now):
                self.events.append({"type": "jump", "id": hamster.user_id, "x": round(hamster.x, 1)})
            return

    def _bot_decide(self, hamster, now, tuning):
        self._forget_old_bot_errors(hamster)
        target = self._bot_choose_target(hamster, now, tuning)
        hamster.bot_target_id = target.id if target is not None else None
        threat_x = None
        ignore_bad = tuning["ignore_bad"] > 0 and random.random() < tuning["ignore_bad"]
        if not ignore_bad and not self._bot_risk_worth_it(hamster, target, now, tuning):
            threat_x = self._bot_threat_x(hamster, now, tuning)
        if threat_x is not None:
            hamster.bot_mode = "dodge"
            hamster.bot_threat_x = threat_x
        elif target is not None:
            hamster.bot_mode = "chase"
            hamster.bot_threat_x = None
        else:
            hamster.bot_mode = "idle"
            hamster.bot_threat_x = None
        self._bot_maybe_ability(hamster, now, tuning)

    def _forget_old_bot_errors(self, hamster):
        live = {item.id for item in self.items}
        hamster.bot_item_error = {item_id: error for item_id, error in hamster.bot_item_error.items()
                                  if item_id in live}

    def _perceived_x(self, hamster, item, aim_error):
        # Roll the miss once per item so the bot doesn't wobble around the real spot.
        if item.id not in hamster.bot_item_error:
            hamster.bot_item_error[item.id] = random.uniform(-aim_error, aim_error)
        return item.x + hamster.bot_item_error[item.id]

    def _mouth_time(self, item):
        if item.speed <= 0:
            return 999.0
        return max(0.0, (FLOOR_Y - item.y) / item.speed)

    def _can_reach(self, hamster, item_x, travel, now, extra=0):
        gap = abs(item_x - hamster.x) - (hamster.width / 2 + ITEM_SIZE / 4 + extra)
        if gap <= BOT_REACH_SLACK:
            return True
        speed = hamster.speed(now)
        if speed <= 0:
            return False
        return (gap / speed) <= travel + BOT_REACH_SLACK

    def _item_by_id(self, item_id):
        if item_id is None:
            return None
        return self._item_index.get(item_id)

    def _bot_choose_target(self, hamster, now, tuning):
        # Keep the current snack until it's gone or the bot can no longer get under it.
        current = self._item_by_id(hamster.bot_target_id)
        if current is not None and not ITEM_TYPES[current.type]["bad"]:
            travel = self._mouth_time(current)
            perceived = self._perceived_x(hamster, current, tuning["aim_error"])
            if travel > 0 and self._can_reach(hamster, perceived, travel, now):
                return current
        best = None
        best_score = -1.0
        for item in self.items:
            if ITEM_TYPES[item.type]["bad"] or item.y >= FLOOR_Y:
                continue
            travel = self._mouth_time(item)
            if travel <= 0:
                continue
            perceived = self._perceived_x(hamster, item, tuning["aim_error"])
            reachable = self._can_reach(hamster, perceived, travel, now)
            points = ITEM_TYPES[item.type]["points"]
            score = points / max(travel, 0.2)
            if item.type in ("golden_seed", "chicken"):
                score *= BOT_PRIZE_BONUS
            if not reachable:
                score *= BOT_UNREACHABLE_FACTOR
            if score > best_score:
                best = item
                best_score = score
        return best

    def _bot_risk_worth_it(self, hamster, target, now, tuning):
        # A golden seed or grandpa's chicken is worth stepping under something sharp.
        if target is None or ITEM_TYPES[target.type]["points"] < BOT_RISK_POINTS:
            return False
        travel = self._mouth_time(target)
        perceived = self._perceived_x(hamster, target, tuning["aim_error"])
        return travel > 0 and self._can_reach(hamster, perceived, travel, now)

    def _bot_threat_x(self, hamster, now, tuning):
        """Landing x of the soonest bad item the bot can't step out from under in time."""
        reach = hamster.width / 2 + ITEM_SIZE / 4
        speed = max(hamster.speed(now), 1)
        soonest_x = None
        soonest_t = None
        for item in self.items:
            if not ITEM_TYPES[item.type]["bad"]:
                continue
            travel = self._mouth_time(item)
            if travel <= 0:
                continue
            perceived = self._perceived_x(hamster, item, tuning["aim_error"])
            overlap = reach - abs(perceived - hamster.x)
            if overlap <= 0:
                continue
            if travel <= (overlap / speed) + BOT_DODGE_MARGIN:
                if soonest_t is None or travel < soonest_t:
                    soonest_x = perceived
                    soonest_t = travel
        return soonest_x

    def _bot_apply_move(self, hamster, now, tuning):
        if hamster.bot_mode == "dodge" and hamster.bot_threat_x is not None:
            reach = hamster.width / 2 + ITEM_SIZE / 4
            if abs(hamster.x - hamster.bot_threat_x) > reach + BOT_DODGE_CLEAR:
                hamster.moving_left = False
                hamster.moving_right = False
                return
            if hamster.x >= hamster.bot_threat_x:
                hamster.moving_left = False
                hamster.moving_right = True
            else:
                hamster.moving_left = True
                hamster.moving_right = False
            return

        target = self._item_by_id(hamster.bot_target_id)
        if hamster.bot_mode != "chase" or target is None:
            hamster.moving_left = False
            hamster.moving_right = False
            return
        self._bot_steer(hamster, self._perceived_x(hamster, target, tuning["aim_error"]))

    def _bot_steer(self, hamster, target_x):
        if abs(target_x - hamster.x) <= BOT_STEER_DEADZONE:
            hamster.moving_left = False
            hamster.moving_right = False
        elif target_x < hamster.x:
            hamster.moving_left = True
            hamster.moving_right = False
        else:
            hamster.moving_left = False
            hamster.moving_right = True

    def _bot_maybe_ability(self, hamster, now, tuning):
        if now < hamster.ability_ready_at or hamster.is_fainted(now):
            return
        if not self._bot_ability_ready_moment(hamster, now, tuning):
            return
        if random.random() > tuning["ability_chance"]:
            return
        hamster.use_ability(now, self)

    def _bot_ability_ready_moment(self, hamster, now, tuning):
        if hamster.animal == "hamster":
            return self._hamster_should_pouch(hamster, now, tuning)
        if hamster.animal == "cat":
            return self._cat_should_pounce(hamster, now, tuning)
        if hamster.animal == "dog":
            return self._dog_should_bark(hamster, now, tuning)
        return False

    def _hamster_should_pouch(self, hamster, now, tuning):
        # Open up when two or more good snacks will land in reach during the pouch window.
        if hamster.pouch_is_open(now):
            return False
        count = 0
        for item in self.items:
            if ITEM_TYPES[item.type]["bad"]:
                continue
            travel = self._mouth_time(item)
            if travel <= 0 or travel > POUCH_OPEN_SECONDS:
                continue
            perceived = self._perceived_x(hamster, item, tuning["aim_error"])
            if self._can_reach(hamster, perceived, travel, now):
                count += 1
        return count >= 2

    def _cat_should_pounce(self, hamster, now, tuning):
        if hamster.is_dashing(now):
            return False
        for item in self.items:
            info = ITEM_TYPES[item.type]
            if info["bad"] or info["points"] < BOT_RISK_POINTS:
                continue
            travel = self._mouth_time(item)
            if travel <= 0:
                continue
            perceived = self._perceived_x(hamster, item, tuning["aim_error"])
            if self._can_reach(hamster, perceived, travel, now):
                continue
            if self._can_reach_with_dash(hamster, perceived, travel, now):
                hamster.facing = -1 if perceived < hamster.x else 1
                return True
        return False

    def _can_reach_with_dash(self, hamster, item_x, travel, now):
        distance = hamster.pounce_distance()
        direction = -1 if item_x < hamster.x else 1
        half = hamster.width / 2
        if travel <= POUNCE_DURATION:
            progress = 0 if POUNCE_DURATION <= 0 else travel / POUNCE_DURATION
            pos = hamster.x + direction * distance * progress
            pos = max(half, min(WORLD_WIDTH - half, pos))
            reach = hamster.width / 2 + ITEM_SIZE / 4 + POUNCE_CATCH_BONUS
            return abs(item_x - pos) <= reach
        landing = hamster.x + direction * distance
        landing = max(half, min(WORLD_WIDTH - half, landing))
        reach = hamster.width / 2 + ITEM_SIZE / 4
        locked_until = POUNCE_DURATION + POUNCE_LAND_LOCK
        if travel <= locked_until:
            return abs(item_x - landing) <= reach
        # After the landing lock the cat can walk the rest of the way.
        time_left = travel - locked_until
        gap = abs(item_x - landing) - reach
        if gap <= BOT_REACH_SLACK:
            return True
        speed = hamster.speed(now)
        if speed <= 0:
            return False
        return (gap / speed) <= time_left + BOT_REACH_SLACK

    def _dog_should_bark(self, hamster, now, tuning):
        radius = BARK_RADIUS_DUEL if len(self.players) <= 2 else BARK_RADIUS
        valuables = []
        for item in self.items:
            info = ITEM_TYPES[item.type]
            if info["bad"] or info["points"] < BOT_RISK_POINTS or item.y >= FLOOR_Y:
                continue
            perceived = self._perceived_x(hamster, item, tuning["aim_error"])
            if abs(perceived - hamster.x) <= radius:
                valuables.append((item, perceived))
        if not valuables:
            return False
        for other in self.players.values():
            if other.user_id == hamster.user_id:
                continue
            if other.is_fainted(now) or not other.connected:
                continue
            if abs(other.x - hamster.x) > radius:
                continue
            for item, perceived in valuables:
                if abs(perceived - other.x) <= radius:
                    return True
        # Or bark just to tug a valuable snack that isn't already in the dog's mouth.
        reach = hamster.width / 2 + ITEM_SIZE / 4
        for item, perceived in valuables:
            if abs(perceived - hamster.x) > reach:
                return True
        return False

    # ---------- Sending data ----------
    def roster(self):
        return [h.roster_dict() for h in self.players.values()]

    def roster_key(self):
        # Changes whenever someone joins, leaves, or switches animal/color.
        return tuple((h.user_id, h.animal, h.color) for h in self.players.values())

    def state_dict(self, now):
        return {
            "status": self.status,
            "round": self.round_number,
            "total_rounds": self.settings["rounds"],
            "time_left": max(0, round(self.phase_ends_at - now, 1)),
            "hamsters": [h.to_dict(now) for h in self.players.values()],
            "items": [i.to_dict() for i in self.items],
            "grandpa": None if self.grandpa_x is None else {"x": round(self.grandpa_x, 1)},
            "frenzy": self.frenzy,
            "events": self.events,
        }

    def standings(self):
        # Same total score is a shared place. The tie-break only decides who is
        # listed first (better single round, then more snacks, then fewer hits).
        ranked = sorted(self.players.values(), key=lambda h: (
            -h.total_score, -h.best_round_score, -h.food_caught, h.hits_taken, h.username,
        ))
        rows = []
        place = 0
        last_score = None
        for index, h in enumerate(ranked, start=1):
            if h.total_score != last_score:
                place = index
                last_score = h.total_score
            rows.append({
                "user_id": h.user_id,
                "username": h.username,
                "animal": h.animal,
                "color": h.color,
                "total_score": h.total_score,
                "food_caught": h.food_caught,
                "hits_taken": h.hits_taken,
                "best_round_score": h.best_round_score,
                "placement": place,
                "is_bot": h.is_bot,
            })
        return rows

    def match_result(self):
        # The exact format Teammate B's save_match_result expects (README 7c).
        # Bots have no user row, so only humans are saved. Placement still counts bots,
        # so a human who came in 2nd behind a bot is saved as 2nd.
        humans = [p for p in self.standings() if not p["is_bot"]]
        return {
            "room_code": self.code,
            "rounds": self.settings["rounds"],
            "max_players": self.settings["max_players"],
            "started_at": self.started_at,
            "ended_at": utcnow(),
            "players": [{k: p[k] for k in ("user_id", "total_score", "food_caught",
                                           "hits_taken", "best_round_score", "placement")}
                        for p in humans],
        }
