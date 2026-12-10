# game/events.py  (owner: Arielle)
# Socket.IO events for the lobby and the game, plus the game loop.
#
# Same pattern as the "echo" example in lecture:
#   @socketio.on("event_name")   <- runs when the browser does socket.emit("event_name", data)
#   emit("event_name", data)     <- sends a message back to the browser
#
# Socket.IO "rooms" let us send a message to everyone in one game at once:
#   emit("room_update", data, to=code)

import time
from flask import current_app, request
from flask_login import current_user
from flask_socketio import emit, join_room as sio_join_room, leave_room as sio_leave_room

from extensions import socketio
from game.rooms import (
    Room, rooms, user_rooms, rooms_lock, make_room_code, TICK_RATE,
    DISCONNECT_GRACE_SECONDS,
)
from pages import save_match_result

# Every game timer uses this clock. time.time() can jump when the server's clock
# is corrected; time.monotonic() only ever moves forward at a steady pace.
clock = time.monotonic


# sid -> user id. The disconnect event sometimes no longer has the login session,
# and a closed tab still has to be matched to the animal that tab was playing.
socket_users = {}


def _bind_socket(user_id):
    socket_users[request.sid] = user_id


def _socket_user_id():
    """Who this browser is. The id saved at join avoids a database lookup."""
    user_id = socket_users.get(request.sid)
    if user_id is not None:
        return user_id
    # The socket isn't bound yet (the game page just connected). Fall back once.
    if current_user.is_authenticated:
        return current_user.id
    return None


def _drop_socket(user_id, sid, on_purpose=False):
    """The browser for this seat went away. A newer tab for the same person doesn't count.

    on_purpose: the page said it was closing ("abandon"). Otherwise the connection
    just dropped, which is often a Wi-Fi blip that reconnects a moment later.
    """
    with rooms_lock:
        code = user_rooms.get(user_id)
        room = rooms.get(code) if code else None
        if room is None:
            return
        hamster = room.players.get(user_id)
        if hamster is None:
            return
        if hamster.socket_id and sid and hamster.socket_id != sid:
            return
        if room.status == "lobby" and user_id not in room.holding_seats:
            if on_purpose:
                # Left the lobby page (closed the tab, refreshed, opened another page).
                _remove_from_room(room, user_id)
                return
            # A dropped connection. lobby.js rejoins as soon as it reconnects, so
            # keep the seat (and the room, if they're the host) for the grace period.
            if room.mark_disconnected(user_id, clock(), sid):
                socketio.start_background_task(_release_lobby_seat, room.code, user_id)
                emit("room_update", room.lobby_dict(), to=room.code)
            return
        # A hop between the lobby page and the game page, a refresh, or the rematch
        # trip back to the lobby disconnects for a moment. Keep the seat until the
        # grace period is up. holding_seats is that rematch trip.
        room.mark_disconnected(user_id, clock(), sid)


def _release_lobby_seat(code, user_id):
    # A lobby connection dropped. If it hasn't come back by now, free the seat.
    socketio.sleep(DISCONNECT_GRACE_SECONDS)
    payload = None
    with rooms_lock:
        room = rooms.get(code)
        if room is None or room.status != "lobby":
            return   # once the match starts, the game loop handles leavers
        hamster = room.players.get(user_id)
        if hamster is None or hamster.connected or hamster.disconnected_at is None:
            return
        if clock() - hamster.disconnected_at < DISCONNECT_GRACE_SECONDS - 0.1:
            return   # they came back and dropped again; that drop has its own timer
        room.remove_player(user_id)
        if user_rooms.get(user_id) == code:
            user_rooms.pop(user_id, None)
        if room.human_count() == 0:
            rooms.pop(code, None)
        else:
            payload = room.lobby_dict()
    if payload:
        socketio.emit("room_update", payload, to=code)


# ---------- Connecting ----------
@socketio.on("connect")
def on_connect():
    # Only logged-in users can connect (current_user works here thanks to Flask-Login)
    if not current_user.is_authenticated:
        return False


@socketio.on("disconnect")
def on_disconnect(reason=None):
    sid = request.sid
    user_id = current_user.id if current_user.is_authenticated else socket_users.get(sid)
    socket_users.pop(sid, None)
    if user_id is None:
        return
    _drop_socket(user_id, sid)


@socketio.on("abandon")
def on_abandon(data=None):
    # The page is unloading (tab closed, or they opened a different page) and they
    # did not click Leave Room. Said while the socket is still up, so we don't wait
    # for the connection to time out before the grace period starts.
    if not current_user.is_authenticated:
        return
    _drop_socket(current_user.id, request.sid, on_purpose=True)


def _remove_from_room(room, user_id):
    room.remove_player(user_id)
    user_rooms.pop(user_id, None)
    # Bots don't keep a lobby open after the last human leaves.
    if room.human_count() == 0:
        rooms.pop(room.code, None)
    else:
        emit("room_update", room.lobby_dict(), to=room.code)


def _leave_current_room():
    code = user_rooms.get(current_user.id)
    room = rooms.get(code)
    if room is not None:
        sio_leave_room(room.code)
        _remove_from_room(room, current_user.id)


def _close_room(room):
    """Caller holds rooms_lock. Forget a room and everyone's link to it."""
    rooms.pop(room.code, None)
    for user_id in list(room.players):
        if user_rooms.get(user_id) == room.code:
            user_rooms.pop(user_id, None)


# ---------- Lobby events (README section 7d) ----------
@socketio.on("create_room")
def on_create_room(data=None):
    with rooms_lock:
        _leave_current_room()
        code = make_room_code()
        room = Room(code, current_user.id)
        hamster = room.add_player(current_user)
        hamster.socket_id = request.sid
        _bind_socket(current_user.id)
        rooms[code] = room
        user_rooms[current_user.id] = code
        sio_join_room(code)
        emit("room_update", room.lobby_dict(), to=code)


@socketio.on("join_room")
def on_join_room(data):
    code = str((data or {}).get("code", "")).strip().upper()
    with rooms_lock:
        room = rooms.get(code)
        if room is None:
            emit("lobby_error", {"message": "There's no room with that code."})
            return
        if current_user.id in room.players:
            # The match is already going (or sitting on the results screen).
            # Taking over socket_id here used to make this lobby tab's disconnect
            # look like the player left the game.
            if room.status != "lobby":
                emit("game_starting", {"code": room.code})
                return
            room.holding_seats.discard(current_user.id)
            room.mark_connected(current_user.id, request.sid)
            _bind_socket(current_user.id)
            user_rooms[current_user.id] = code
            sio_join_room(code)
            # Everyone, so the "reconnecting" note next to this player goes away.
            emit("room_update", room.lobby_dict(), to=code)
            return
        if room.status != "lobby":
            emit("lobby_error", {"message": "That game already started."})
            return
        if room.is_full():
            emit("lobby_error", {"message": "That room is full."})
            return
        _leave_current_room()
        hamster = room.add_player(current_user)
        if hamster is None:
            emit("lobby_error", {"message": "That room is full."})
            return
        hamster.socket_id = request.sid
        _bind_socket(current_user.id)
        user_rooms[current_user.id] = code
        sio_join_room(code)
        emit("room_update", room.lobby_dict(), to=code)


@socketio.on("leave_room")
def on_leave_room(data=None):
    with rooms_lock:
        _leave_current_room()


@socketio.on("update_settings")
def on_update_settings(data):
    data = data or {}
    with rooms_lock:
        room = rooms.get(user_rooms.get(current_user.id))
        if room is None or room.host_id != current_user.id or room.status != "lobby":
            return
        message = room.apply_settings(data)
        if message:
            emit("lobby_error", {"message": message})
            return
        emit("room_update", room.lobby_dict(), to=room.code)


@socketio.on("select_character")
def on_select_character(data):
    data = data or {}
    with rooms_lock:
        room = rooms.get(user_rooms.get(current_user.id))
        if room is None or room.status != "lobby":
            return
        message = room.set_character(
            current_user.id,
            data.get("animal"),
            data.get("color"),
            bool(data.get("confirm")),
        )
        if message:
            emit("lobby_error", {"message": message})
            return
        emit("room_update", room.lobby_dict(), to=room.code)


@socketio.on("start_game")
def on_start_game(data=None):
    with rooms_lock:
        room = rooms.get(user_rooms.get(current_user.id))
        if room is None or room.host_id != current_user.id or room.status != "lobby":
            return
        if not room.all_confirmed():
            emit("lobby_error", {"message": "Everyone needs to confirm an animal and a color first."})
            return
        # (Starting alone is allowed - it works as solo practice mode.)
        room.start_match(clock())
        code = room.code
    app = current_app._get_current_object()
    socketio.start_background_task(game_loop, app, code)
    emit("game_starting", {"code": code}, to=code)


def _arm_rematch(room):
    """Caller holds rooms_lock. Returns the room code everyone should reopen."""
    room.reset_for_next_lobby()
    room.holding_seats = {
        user_id for user_id, hamster in room.players.items() if not hamster.is_bot
    }
    return room.code


def _launch_rematch(code):
    socketio.start_background_task(_release_unclaimed_seats, code)
    socketio.emit("return_to_lobby", {"code": code}, to=code)


@socketio.on("rematch")
def on_rematch(data=None):
    # The host brings everyone still here back to this same lobby.
    # Anyone else is asking: the podium shows that, and the host decides.
    with rooms_lock:
        code = user_rooms.get(current_user.id)
        room = rooms.get(code)
        if room is None or room.status != "over" or current_user.id not in room.players:
            return
        if room.host_id != current_user.id:
            room.rematch_requests.add(current_user.id)
            emit("rematch_requested", {"username": current_user.username}, to=room.code)
            return
        code = _arm_rematch(room)
    _launch_rematch(code)


def _release_unclaimed_seats(code):
    # Someone closed the results screen instead of following the group back.
    socketio.sleep(DISCONNECT_GRACE_SECONDS)
    payload = None
    with rooms_lock:
        room = rooms.get(code)
        # If the host already started the rematch, the game loop's grace period
        # handles anyone still away (and tells everyone they left).
        if room is None or room.status != "lobby":
            return
        for user_id in list(room.holding_seats):
            hamster = room.players.get(user_id)
            room.holding_seats.discard(user_id)
            if hamster is None or hamster.connected:
                continue
            room.remove_player(user_id)
            if user_rooms.get(user_id) == code:
                user_rooms.pop(user_id, None)
        empty = room.human_count() == 0
        payload = None if empty else room.lobby_dict()
        if empty:
            rooms.pop(code, None)
    if payload:
        socketio.emit("room_update", payload, to=code)


def _watch_finished_room(app, code):
    # The match loop has stopped. Drop humans who leave the results screen
    # and never rematch, then close the room once nobody is left.
    # If the host is the one who left, the next human still here becomes host.
    while True:
        socketio.sleep(1)
        notice = None
        rematch_code = None
        with rooms_lock:
            room = rooms.get(code)
            if room is None or room.status != "over":
                return
            try:
                room._drop_leavers(clock())
                if room.human_count() == 0:
                    rooms.pop(code, None)
                    return
                notice = room.pending_host_left
                room.pending_host_left = None
                if notice:
                    # The host is gone from the standings. The next human has the title.
                    notice = {
                        "host_id": notice["host_id"],
                        "standings": room.standings(),
                    }
                    if notice["host_id"] in room.rematch_requests:
                        # They already clicked Rematch, and now the button is theirs.
                        rematch_code = _arm_rematch(room)
            except Exception:
                app.logger.exception("Watching finished room %s failed; closing it.", code)
                _close_room(room)
                return
        if notice:
            socketio.emit("host_left", notice, to=code)
        if rematch_code:
            _launch_rematch(rematch_code)
            return


# ---------- Game events ----------
@socketio.on("join_game")
def on_join_game(data):
    # The game page sends this as soon as it connects
    code = str((data or {}).get("code", "")).strip().upper()
    with rooms_lock:
        room = rooms.get(code)
        if room is None or current_user.id not in room.players:
            emit("game_error", {"message": "That game doesn't exist or you're not in it."})
            return
        if room.status == "lobby":
            # A rematch already took this room back to the lobby (an old game tab
            # reconnected, or was refreshed). No game loop is running, so no state
            # would ever arrive here. Send them to the lobby instead.
            emit("return_to_lobby", {"code": room.code})
            return
        room.mark_connected(current_user.id, request.sid)
        _bind_socket(current_user.id)
        user_rooms[current_user.id] = code
        sio_join_room(code)
        # Names, animals, and colors. "state" only carries what changes each tick.
        emit("roster", {"players": room.roster()})
        emit("game_joined", {"you": current_user.id})
        # A refresh of the results screen should get the podium back.
        if room.status == "over":
            emit("game_over", {
                "standings": room.standings(),
                "host_id": room.host_id,
                "host_left": bool(room.former_host_name),
                "code": room.code,
            })


def _this_tabs_hamster(user_id):
    """Caller holds rooms_lock. The hamster this browser tab is playing, or None.

    Only the tab that joined most recently steers. An older tab for the same
    account (say, a second game tab) is ignored.
    """
    room = rooms.get(user_rooms.get(user_id))
    if room is None:
        return None, None
    hamster = room.players.get(user_id)
    if hamster is None or hamster.is_bot or not hamster.connected:
        return room, None
    if hamster.socket_id != request.sid:
        return room, None
    return room, hamster


@socketio.on("ability")
def on_ability(data=None):
    # The browser only says "I pressed the ability button". The server decides
    # whether it actually fires (cooldown, faint, not playing, and so on).
    user_id = _socket_user_id()
    if user_id is None:
        return
    with rooms_lock:
        room, hamster = _this_tabs_hamster(user_id)
        if hamster is None:
            return
        room.request_ability(user_id)


def _input_seq(data):
    """The browser numbers each key change and jump so it can tell which ones this state includes."""
    try:
        seq = int((data or {}).get("seq") or 0)
    except (TypeError, ValueError):
        return 0
    if seq < 1 or seq > 1_000_000_000:
        return 0
    return seq


def _remember_seq(hamster, seq):
    if not seq:
        return
    # A big step backward means this is a new page (its counter restarted).
    if seq > hamster.last_input_seq or hamster.last_input_seq - seq > 500:
        hamster.last_input_seq = seq


@socketio.on("jump")
def on_jump(data=None):
    # Same idea as "ability": the browser asks, the server decides if it can jump.
    user_id = _socket_user_id()
    if user_id is None:
        return
    with rooms_lock:
        room, hamster = _this_tabs_hamster(user_id)
        if hamster is None:
            return
        _remember_seq(hamster, _input_seq(data))
        room.request_jump(user_id)


@socketio.on("input")
def on_input(data):
    # data looks like {"left": true, "right": false, "seq": 4}
    user_id = _socket_user_id()
    if user_id is None:
        return
    data = data or {}
    with rooms_lock:
        _room, hamster = _this_tabs_hamster(user_id)
        if hamster is None:
            return
        hamster.moving_left = bool(data.get("left"))
        hamster.moving_right = bool(data.get("right"))
        _remember_seq(hamster, _input_seq(data))


# ---------- The game loop ----------
def game_loop(app, code):
    # Runs in the background for one match: update -> send state -> wait -> repeat.
    # Sleep until a fixed deadline. A slow tick used to make every later tick late,
    # because the wait was always "50ms after the work finished".
    period = 1 / TICK_RATE
    last = clock()
    next_tick = last
    last_roster_key = None
    while True:
        delay = next_tick - clock()
        if delay > 0:
            socketio.sleep(delay)
        now = clock()
        dt = now - last
        last = now
        # A stalled tick used to fling every animal and snack across the kitchen.
        # Drop the extra time; the round clock still follows the real clock.
        if dt < 0:
            dt = 0.0
        elif dt > 0.1:
            dt = 0.1

        round_standings = None
        crashed = False
        with rooms_lock:
            room = rooms.get(code)
            if room is None:
                return
            try:
                event = room.update(now, dt)
                state = room.state_dict(now)
                # Names, animals, and colors only go out when someone joins or leaves.
                roster_key = room.roster_key()
                if roster_key != last_roster_key:
                    state["roster"] = room.roster()
                    last_roster_key = roster_key
                departed = list(room.departed)
                if event == "round_over":
                    round_standings = room.standings()
                elif event == "game_over":
                    standings = room.standings()
                    result = room.match_result()
                    host_id = room.host_id
                    host_left = bool(room.former_host_name)
                    # Keep the room so this group can rematch with the same settings.
                elif event == "abandoned":
                    # Every human left (bots don't keep the match going). Nothing to save.
                    rooms.pop(code, None)
            except Exception:
                # Without this, one bug would stop this thread silently and leave the
                # room stuck in "playing" forever, with everyone frozen in it.
                app.logger.exception("The game loop for room %s crashed; closing the room.", code)
                _close_room(room)
                crashed = True

        if crashed:
            socketio.emit("game_error", {
                "message": "Something went wrong with this game, sorry! Back to the lobby.",
            }, to=code)
            return

        socketio.emit("state", state, to=code)
        if departed:
            socketio.emit("player_left", {"usernames": departed}, to=code)

        if event == "round_over":
            socketio.emit("round_over", {"standings": round_standings}, to=code)
        elif event == "abandoned":
            return
        elif event == "game_over":
            socketio.emit("game_over", {
                "standings": standings,
                "host_id": host_id,
                "host_left": host_left,
                "code": code,
            }, to=code)
            socketio.start_background_task(_watch_finished_room, app, code)
            # Save to the database (Teammate B's function).
            # Database code needs the "app context", just like create_db.py.
            with app.app_context():
                try:
                    save_match_result(result)
                except Exception:
                    app.logger.exception("Couldn't save the match for room %s", code)
            return

        next_tick += period
        # Work ran long and the deadline is already past. Sprint-catchup would dump
        # a burst of snapshots. Start the next gap from now instead.
        if next_tick < clock():
            next_tick = clock() + period
