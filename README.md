<p align="center">
  <img src="static/assets/hero-family.png" alt="Grandpa hugging a hamster, a cat, and a dog" width="420">
</p>

# 🐹🐱🐶 Chow Down Showdown

## 1. What's the game?

Grandpa is sitting at the kitchen table, sneaking food scraps off the edge for the pets on the kitchen floor. Everyone tries to catch the falling food.

- Move **left and right** with the arrow keys or A and D. **Space** jumps. **X** uses your ability. Phones get on-screen left, jump, ability, and right buttons.
- **Jump** to hop over the other animals or snatch food out of the air. You can only jump from the floor, and not while fainted, pouncing, or locked after an ability. Landing on someone bounces you back up and slides you off their back. After 3 bounces in a row you just land. Animals that are jumping or pouncing pass through everyone else. Bots jump too when someone is in the way: easy ones often miss the chance, normal ones usually take it, and hard ones always do.
- Each **round lasts 30 seconds**. A match is 3 rounds by default. The host can change rounds (1–5), max players (2–4), round length, countdown, the break between rounds, and how long a faint lasts.
- **Good food** gives points: a seed is 1, cheese or a carrot is 3, and the rare golden seed is 10.
- **Bad stuff** (a fork, a hot pepper, a slipper) costs you one of your 3 hearts. Lose all 3 and you faint for a few seconds and drop some points.
- Every catch makes you **chubbier**. A chubbier pet catches more but moves slower. Everyone goes back to normal size each round.
- **Pick an animal before the match starts.** Hamster, cat, or dog, in brown, golden, white, gray, black, or ginger. Confirming locks that animal-and-color pair so nobody else in the room can take the same one. The same color is still open on a different animal. The host can't start until every human has confirmed.
- Each animal has its own ability, and cooldowns reset every round:
  - **Hamster — Cheek Pouch:** store up to 3 good catches, then bank them with a bonus point each. You move slower while the pouch is open.
  - **Cat — Pounce:** a short dash with a wider catch zone. Chubbier cats don't dash as far, and you can't move for a moment after you land.
  - **Dog — Bark:** slows nearby animals (never a full freeze) and tugs falling snacks closer. The bark is a bit wider when only two animals are in the match.
- **Once per round, Grandpa zips along the table** and drops a piece of fried chicken. It scores like a golden seed and gives a short speed boost. If nobody catches it, it just hits the floor.
- The host can add **0–3 bots** (easy, normal, or hard) for practice. A human can take a bot's spot. Starting alone is allowed. If every human leaves, the match ends and nothing is saved.
- The highest total score at the end wins. A podium, confetti, and the standings show up on the game page. Your best single-round score is saved as your **personal record**. Bots are on the podium, but only humans are written to the database.

---

## 2. What we're using 

| Tool | What it's for 
|---|---|
| **Python + Flask** | The server and page routes 
| **Jinja templates** | Our HTML pages, filled in with data
| **CSS** | Making it look nice 
| **JavaScript + fetch (AJAX)** | Updating parts of a page without reloading 
| **Flask-SQLAlchemy (ORM)** | The database, using Python classes instead of raw SQL
| **SQLite** (on our computers) / **PostgreSQL** (on the live site) | Where the data actually lives 
| **Flask-Bcrypt** | Hashing and salting passwords 
| **Flask-Login** | Keeping people logged in
| **python-dotenv + `.env`** | Keeping secrets out of GitHub
| **Flask-SocketIO + Socket.IO JS** | Real-time stuff (lobbies and the game)
| **Flask-Admin** | An admin page for managing the data
| **Render** | Hosting the live website 


---

## 3. Who does what

| Person | Job | Short version |
|---|---|---|
| **Arielle Talania** | Primary game mechanics + art | the project skeleton, the playable game (rules, art, sound, lobby events), and connecting everyone's parts at the end |
| **Marcella Puducay** (Teammate A) | Accounts, security, hosting | Sign-up, login, logout, the User model, the admin page, getting the site live |
| **Sara Filipinas** (Teammate B) | Pages, lobby, stats | All the regular pages, the lobby, profile, leaderboard, saving match results |
| **Briana Gomez** (Teammate C) | Intensity and debuffs | Round-by-round difficulty for 3-, 4-, and 5-round matches, plus debuffs every animal can get |

**Rule of thumb:** Everyone else can also contribute to the game mechanics themselves, it's not just me (Arielle) who can, so feel free to work on that as well when you're done with your parts. 

---

## 4. First-time setup (everyone do this)

Do these steps in order. If any step fails, copy the error message and post it in the group chat.

1. **Install Python** (3.10 or newer) from python.org. On Windows, **tick "Add Python to PATH"** during install. Check that it worked by typing `python --version` in a terminal (on a Mac, use `python3` everywhere).
2. **Install Git** if you don't have it (git-scm.com). Check with `git --version`.
3. **Clone the repo.** 
   ```
   git clone <repo link>
   cd <repo folder name>
   ```
4. **Make a virtual environment**. It keeps this project's packages separate from everything else on your computer.
   ```
   python -m venv venv
   ```
5. **Turn it on.** You need to do this **every time** you open a new terminal for the project.
   - Windows: `venv\Scripts\activate`
   - Mac: `source venv/bin/activate`

   You'll see `(venv)` at the start of your terminal line when it's on.
6. **Install the packages:**
   ```
   pip install -r requirements.txt
   ```
7. **Make your `.env` file.** Copy the file `.env.example`, rename the copy to exactly `.env`, and leave it as it is. With `DATABASE_URL` empty, the app uses a local SQLite file on your computer. ⚠️ **Never commit the `.env` file.** It's already in `.gitignore`.
8. **Run the app:**
   ```
   python app.py
   ```
   Then open `http://localhost:5000` in your browser. If you see the site, you're good to go. The database tables are created automatically the first time.

**Testing before login works:** Until Teammate A finishes sign-up and login, you can log in instantly by visiting `http://localhost:5000/dev/login/anyname`. To test with two players, open a second **incognito** window and use a different name. This shortcut only works on your own computer; it's switched off on the live site.

**Tip:** If you ever change a model (add a column, etc.), delete the `instance/game.sqlite` file and restart the app. Your local test accounts will be wiped, which is fine.

---

## 5. Folder layout (and who owns what)

Every file exists and the app runs. The game itself is already playable: movement, jumping, food, hearts, chubbiness, animal abilities, Grandpa's chicken, bots, real art, and sound. Look for `TODO` comments in your files. They tell you exactly what to fill in.

```
app.py              ← Arielle (starts everything; ask before editing)
extensions.py       ← Arielle (db, bcrypt, login manager, socketio live here)
create_db.py        ← Arielle (optional; app.py creates tables automatically)
models.py           ← already written! User = A's area; Match + MatchPlayer = B's area
auth.py             ← A  (sign-up, login, logout routes)
admin.py            ← A  (Flask-Admin setup)
pages.py            ← B  (pages, API routes, save_match_result)
game/
  rooms.py          ← Arielle (game rules: Room, Hamster, FallingItem classes)
  events.py         ← Arielle (Socket.IO events + the game loop)
  routes.py         ← Arielle (the /game/<code> page)
templates/
  base.html         ← B  (shared layout: nav bar, fonts, etc.)
  index.html        ← B  (landing page)
  login.html        ← B builds the page; A makes the form actually work
  signup.html       ← same as above
  lobby.html        ← B
  game.html         ← Arielle
  profile.html      ← B
  leaderboard.html  ← B
static/
  css/              ← B (except game.css, which is Arielle's)
  js/               ← each person makes their own file, e.g. lobby.js
  assets/           ← Arielle (art and sounds)
requirements.txt    ← tell Arielle if you need to add a package
```

If you need to change a file you don't own, just send a quick message to the owner first.

---

## 6. How we use Git 

Like last time, everyone needs to work on their **own branch** and don't push to `main`. Just in case people forget, here's your guide to copy paste if needed. 

**Starting your branch (one time only):**

```
git checkout -b your-branch-name
```

Use `auth` for A, `pages` for B, `game` for Arielle, and `extras` for C.

**Saving your work:**

```
git add .
git commit -m "short description of what you did"
git push
```

**Getting other people's latest work into your branch:**

```
git checkout main
git pull
git checkout your-branch-name
git merge main
```

**When a feature is done:** Open a **Pull Request** on GitHub from your branch into `main`, and post in the group chat so I can check it and merge it.

---

## 7. How our parts connect

As long as everyone sticks to these names, all our parts will plug together at the end. **Don't rename anything here without telling the group.**

### 7a. Page routes

**Teammate A's routes.** These use normal HTML forms that POST, then redirect:

| Route | What it does |
|---|---|
| `GET /signup` and `POST /signup` | Show the sign-up page / make a new account (form fields: `username`, `password`), then log them in and redirect to `/lobby` |
| `GET /login` and `POST /login` | Show the login page / log in, then redirect to `/lobby` |
| `POST /logout` | Log out and redirect to `/` (a POST form in the nav bar, so other sites can't log you out) |
| `/admin` | The Flask-Admin page (admins only) |

**Teammate B's routes.** Pages are rendered with Jinja templates, and the `/api/...` routes return JSON for fetch:

| Route | What it does |
|---|---|
| `GET /` | Landing page |
| `GET /lobby` | Lobby page (must be logged in) |
| `GET /profile` | The logged-in player's profile, with stats filled in by Jinja |
| `GET /leaderboard` | Leaderboard page |
| `GET /api/leaderboard` | Leaderboard data as JSON, for refreshing without reloading |

**Sign-up rules:**

- Usernames are 3–20 characters, using only letters, numbers, and underscores.
- Passwords are at least 8 characters.
- Usernames must be unique.

**Error messages:** "That username is taken," "Wrong username or password." For login, don't say which of the two was wrong. Show errors with Flask's `flash()` or by passing an `error` variable to the template.

**Arielle's route:** `GET /game/<room_code>` is the game page (must be logged in).

### 7b. Who's logged in? (A gives this to everyone)

Flask-Login is already set up, so **everyone** can use `current_user` to get the logged-in player's `id`, `username`, and `hamster_color`:

- **In Python routes:** add `@login_required` above a route to block logged-out people.
- **Inside Socket.IO events:** `current_user` works there too.
- **In Jinja templates:** `{{ current_user.username }}`.

### 7c. The function Teammate B gives Arielle

**`save_match_result(result)`**, in `pages.py`, saves a finished match. The game calls it once, when a match ends. If every human leaves first, the match is dropped and this function is not called. Bots have no `User` row, so they are left out of `players`. Their scores still count toward placement, so a human who finished behind a bot is saved as 2nd (or lower). `result` is a Python dictionary with:

- `room_code`: like `"HAM42"`
- `rounds` and `max_players`: the settings used
- `started_at` and `ended_at`: Python datetimes
- `players`: a list with one dictionary per player, and each has:
  - `user_id`
  - `total_score`
  - `food_caught`
  - `hits_taken`
  - `best_round_score`
  - `placement` (1 = winner)

**B, you can test this before the game exists.** Just call it yourself with made-up players, then check that the rows show up in the database (Flask-Admin makes this really easy to check).

### 7d. Lobby events (Socket.IO): Teammate B's lobby page uses these

The server handles all of these. B only needs to `socket.emit(...)` when buttons are clicked, and use `socket.on(...)` to update the page when messages come back. `static/js/lobby.js` already does most of it, including the animal picker and the host controls for round length, countdown, break, faint time, and bots.

**The lobby page sends:**

| Event | When | Includes |
|---|---|---|
| `create_room` | "Create Room" clicked | nothing |
| `join_room` | "Join" clicked | `code` |
| `leave_room` | "Leave" clicked | nothing |
| `select_character` | A player picks or locks in an animal | `animal` (`hamster`, `cat`, or `dog`), `color` (`brown`, `golden`, `white`, `gray`, `black`, or `ginger`), `confirm` (`true` locks the pair, `false` is still choosing) |
| `update_settings` | Host changes a setting | any of: `rounds` (1–5), `max_players` (2–4), `round_seconds` (10–120), `countdown_seconds` (1–20), `break_seconds` (0–30), `faint_seconds` (1–15), `bots` (0–3), `bot_difficulty` (`easy`, `normal`, or `hard`) |
| `start_game` | Host clicks "Start" | nothing |

**The server sends back:**

| Event | Meaning | Includes |
|---|---|---|
| `room_update` | Something in the lobby changed, so redraw the lobby | `code`, `host_id`, `players`, `settings` |
| `lobby_error` | Something went wrong | `message` (e.g., "Room is full", "That brown cat is already taken", "Everyone needs to confirm an animal and a color first."). Show it on the page |
| `game_starting` | The host started the game | `code`. Send everyone to `/game/<code>` |

Each player in `room_update` has `id`, `username`, `animal`, `color`, `hamster_color` (same as `color`), `confirmed`, and `is_bot`. `settings` is the full set from the table above, including `bot_difficulty`. Defaults are 3 rounds, 4 players, 30-second rounds, a 3-second countdown, a 5-second break, a 3-second faint, and 0 bots on normal.

Only the host should see the settings controls and the "Start" button. Compare `current_user.id` with `host_id` to know if you're the host. You can put the user id into the page with Jinja so your JavaScript can read it. The Start button stays disabled until every human has confirmed. Bots are always confirmed, and a bot never becomes the host. The first countdown of a match stays at least 5 seconds so the game page has time to load, even if the host picked a shorter countdown. Humans plus bots can't be more than `max_players`. A joining human can take a bot's spot.

The lobby page has host controls for every setting in the table above, including `rounds` (1–5) and `max_players` (2–4). Changing one sends `update_settings`.

---

## 8. Database models (Flask-SQLAlchemy)

These are Python classes in `models.py`. Each class becomes a table. **They're already written**, so everyone works from the same tables from day one. You can add columns if you need them; just tell the group.

**`User` (Teammate A's area):**

| Column | Type | Notes |
|---|---|---|
| `id` | Integer | Primary key |
| `username` | String | Unique, not nullable |
| `password_hash` | String | From Flask-Bcrypt. **Never** store the real password |
| `hamster_color` | String | Default: `"brown"` |
| `is_admin` | Boolean | Default: False. Only admins can open `/admin` |
| `created_at` | DateTime | Default: now |

**`Match` and `MatchPlayer` (Teammate B's area):**

`Match`: one row per match.

| Column | Type |
|---|---|
| `id` | Integer, primary key |
| `room_code` | String |
| `rounds` | Integer |
| `max_players` | Integer |
| `started_at` | DateTime |
| `ended_at` | DateTime |
| `winner_id` | Integer, ForeignKey to `user.id` |

`MatchPlayer`: one row for each player in each match.

| Column | Type |
|---|---|
| `id` | Integer, primary key |
| `match_id` | Integer, ForeignKey to `match.id` |
| `user_id` | Integer, ForeignKey to `user.id` |
| `total_score` | Integer |
| `food_caught` | Integer |
| `hits_taken` | Integer |
| `best_round_score` | Integer |
| `placement` | Integer |

The `db.relationship` links are already set up, so you can use `user.match_players` and `match.players`.

**We never write raw SQL strings.** Using the ORM protects us from SQL injection.

---

## 9. Checklists (optional)

Tick things off as you go so we can keep track.

### 🔐 Marcella Puducay (Teammate A): accounts, security, hosting

- [x] Read through the `User` model in `models.py` (it's already written) and the TODOs in `auth.py`
- [x] Make a Render account and get the skeleton site live. Do this early since hosting problems are much easier to fix now than on Dec 13. Create a **Web Service** with:
  - **Build command:** `pip install -r requirements.txt`
  - **Start command:** `gunicorn -w 1 --threads 100 app:app`

  Keep the `-w 1`! The game keeps rooms in the server's memory, so there must be exactly one server process.
- [x] On Render, create a free PostgreSQL database and put its **Internal Database URL** in the web service's **Environment** settings as `DATABASE_URL`, plus a long random `SECRET_KEY`. These go in Render's settings, **not** in GitHub
- [x] `/signup`: check the rules, hash the password with Flask-Bcrypt's `generate_password_hash`, save the user, log them in with Flask-Login's `login_user`
- [x] `/login`: find the user with `User.query.filter_by(...)`, check the password with `check_password_hash`, then `login_user`
- [x] Tell the group when sign-up and login work! (Flask-Login itself is already set up in `app.py`, so you only need `login_user` in your routes.)
- [x] `/admin` with Flask-Admin: views for User, Match, and MatchPlayer. **Hide the `password_hash` column**, and only let users with `is_admin = True` in
- [x] **Bonus security (pick one or both):**
  - **Brute-force protection**: after 5 wrong passwords, lock that account for 5 minutes. Add `failed_logins` and `locked_until` columns to `User`
  - Make sure no secrets are anywhere in the code (they should only be in `.env` and Render settings)
- [x] Test the live site with real sign-ups, on your phone too

### 📄 Sara Filipinas (Teammate B): pages, lobby, stats

- [x] `base.html` with a nav bar, and other pages that `{% extends %}` it
- [x] Rough versions of all your pages (they can be ugly for now, it's fine)
- [x] Sign-up and login forms with the exact field names from section 7a (`username`, `password`)
- [x] Lobby page: create/join buttons, room code input, player list, host settings, start button
- [x] The lobby events in `static/js/lobby.js` already work, including the animal picker and the host controls for round length, countdown, break, faint time, and bots. Add the **rounds (1–5) and max players (2–4)** controls. They send `update_settings` (see section 7d). The server already accepts them
- [x] `save_match_result` in `pages.py`, tested with fake data
- [x] Profile page: games played, wins, total food caught, personal record (highest `best_round_score`). Animal and color are picked in the lobby, not here
- [x] Leaderboard page plus `GET /api/leaderboard`. Fun titles to include: 🏆 **Top Score** (highest personal record), 🍔 **Biggest Appetite** (most food caught in one match), 🛡️ **Iron Stomach** (fewest hits taken, minimum 5 games played)
- [x] Make the pages look nice and match the game's style 

### 🎮 Arielle Talania: game + art

- [x] Project skeleton and `requirements.txt`
- [x] Lobby events, rooms, and the game loop with Flask-SocketIO (`game/events.py`, `game/rooms.py`)
- [x] Match flow: countdown, 30-second rounds, score break between rounds, podium at the end, and `save_match_result` for humans only
- [x] Movement, jumping (hop over animals or catch food in the air, bounce off someone's back), falling food, catching, hearts, fainting, and chubbiness. Food slides off the table edge in the kitchen art
- [x] Animal select in the lobby: hamster, cat, or dog, six colors, confirm to lock a unique animal-and-color pair. Start is blocked until every human confirms. Solo practice is allowed
- [x] Abilities: Cheek Pouch, Pounce, and Bark, with cooldowns, HUD, and the on-screen ability button
- [x] Grandpa's visit once per round, plus the fried-chicken speed boost
- [x] Bots (0–3, easy / normal / hard). They fill empty slots, give the combo up if a human takes it, and don't keep a match going after the last human leaves
- [x] Real art in `static/assets/`: kitchen layers, item sprites, idle / catch / flinch / faint poses for every animal and color, and Grandpa's blink frames
- [x] Sound and polish: Cheek Pouch, Pounce, and Bark play `hamster_pouch.mp3`, `cat_pounce.mp3`, and `dog_bark.mp3` when those files are present (otherwise the synthesized beep). Jump, bounce, catches, and the rest are synthesized. `kitchen_theme.mp3` has a mute button. Also popups, banners, screen shake, dash trail, bark ring, confetti, and the podium
- [x] Players who leave mid-game: an 8-second grace period (so the hop from lobby to the game page doesn't kick anyone), then they're removed, the room gets a "left the game" notice, and the match is abandoned with nothing saved if no humans are left
- [ ] Keep playtesting and tweak the numbers at the top of `game/rooms.py` if a match feels off

### 🧩 Briana Gomez (Teammate C): intensity and debuffs

- [x] Matches can already be 1–5 rounds. The host control is on the lobby page, and `game/rooms.py` already accepts `rounds` from 1 to 5. Intensity can be hardcoded from the current round and `settings["rounds"]` in `rooms.py`.
- [ ] Apply this curve in `game/rooms.py`. Columns are the round number. Rows are how many rounds the match has.

  | Match length | Round 1 | Round 2 | Round 3 | Round 4 | Round 5 |
  |---|---|---|---|---|---|
  | 3 rounds | base | base | hard | | |
  | 4 rounds | base | base | hard with a debuff | hard with a debuff | |
  | 5 rounds | base | base | hard | hard | very hard |

- [ ] **Hard:** food falls at 1.2× speed, the gap between spawns is 0.85×, and bad items are 1.5× as likely.
- [ ] **Hard with a debuff:** the same numbers as hard, plus one debuff for that round. On the current plan this is rounds 3 and 4 of a 4-round match. Still open with the group: drop the debuff from 4-round matches and save it for round 5, so the debuff stands out more.
- [ ] **Very hard:** food falls at 1.35× speed, the gap between spawns is 0.75×, bad items are 2× as likely, plus a debuff and the frenzy Arielle already built (double points, faster food, faster music on the last round).
- [ ] Debuffs hit every animal, not one species. Ideas so far: **Full bellies** (everyone moves slower) and **Sticky paws** (nobody can use their ability). Add at least one more, then pick which one each debuff round uses.

---

## 10. Testing before the demo

- [ ] Sign up, log out, and log back in
- [ ] A wrong password shows an error
- [ ] You can't open the lobby, game, or profile page while logged out
- [ ] A normal user can't open `/admin`
- [ ] A username like `<script>alert(1)</script>` gets rejected by the sign-up rules (XSS check)
- [ ] Create a room on one device and join it from another (try a phone)
- [ ] The host can change settings; other players can't
- [ ] Play a full match with 3–4 people at once
- [ ] Results show up on the profile, the leaderboard, and the admin page afterward
- [ ] Leaving in the middle of a game doesn't break things for everyone else

---

## 11. The demo plan

1. **Intro + pitch**: what the game is, and which course topics we used.
2. **Sign up and log in live**: explain password hashing and salting, plus any bonus security.
3. **Lobby**: create a room, have the others join, change settings.
4. **Play a match live** (everyone plays): explain how WebSockets keep everyone in sync.
5. **Profile, leaderboard, and admin page**: show that the results were saved.

**Before the demo:** Open the live site about 10 minutes early. Render's free hosting "falls asleep" when nobody uses it, so it needs a minute to wake up.

---

## 12. When you get stuck

- **Check the lecture slides first.** Almost everything we do has an example there.
- When you ask, include:
  - What you were trying to do
  - The **exact** error message (a screenshot works)
  - What you already tried
- **The most common problem:** forgetting to turn on the virtual environment. If you get "No module named flask," check for `(venv)` in your terminal.
- Search the error message online, or ask an AI to explain it. Just make sure you understand whatever you paste in, because you might have to explain it during the demo.