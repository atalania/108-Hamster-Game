// game.js (owner: Arielle)
// Draws the game and sends keyboard input to the server.
//
// The SERVER runs the real game (game/rooms.py). 20 times a second it sends a
// "state" message with where every hamster and item is. Your own animal doesn't
// wait for that: it moves the moment you press a key, and a server update only
// nudges it if the two disagree. Everyone else, the food, and Grandpa glide
// between those updates, and keep coasting briefly if a packet is late.
//
// Drawing uses plain HTML elements moved with CSS. Swap the
// emoji/colored boxes for real art by changing makeHamster() and makeItem().

const socket = io({
    reconnectionDelay: 400,
    reconnectionDelayMax: 2000,
});

const ITEM_SIZE = 40;
const HAMSTER_HEIGHT = 50;
const FLOOR_Y = 440;

const world = document.getElementById("world");
const overlay = document.getElementById("overlay");
const hamsterEls = {};   // user id -> element
const itemEls = {};      // item id -> element
const itemTrack = {};    // item id -> last server position, speed, and where it's drawn

// ---------- Connecting ----------
let reconnecting = false;
let gameStatus = null;

socket.on("connect", () => {
    socket.emit("join_game", { code: ROOM_CODE });
});

// Set when this page is supposed to unload (rematch sends everyone back to the lobby).
// Any other unload — closing the tab, or opening a different page — drops the animal.
let keepSeat = false;
window.addEventListener("pagehide", (event) => {
    if (event.persisted || keepSeat) return;
    socket.emit("abandon");
});

// The server keeps your hamster for a while after the socket drops (see
// DISCONNECT_GRACE_SECONDS). Joining again puts you back on that same animal.
socket.on("disconnect", () => {
    if (gameStatus === "over") return;
    reconnecting = true;
    selfSnap = null;
    showReconnect(true);
});

socket.on("game_joined", () => {
    // New page (or a fresh socket) starts its input numbers over, matching the server.
    inputSeq = 0;
    sentInputs = [];
    selfSnap = null;
    shownSelf = null;
    reconnecting = false;
    showReconnect(false);
    sendInput();
});

socket.on("game_error", (data) => {
    // The podium stays up if the socket blips after the match is already over.
    if (gameStatus === "over") return;
    alert(data.message);
    window.location.href = LOBBY_URL;
});

// ---------- Drawing ----------
const ANIMAL_POSES = ["idle", "catch", "flinch", "faint"];
const preloadedAnimals = new Set();

function preloadImage(src) {
    // Download and decode now, so the first time it's drawn doesn't hitch.
    const img = new Image();
    img.src = src;
    if (img.decode) img.decode().catch(() => {});
}

function preloadAnimal(animal, color) {
    // The first catch, flinch, or faint used to decode its PNG mid-game and hitch.
    if (!animal || !color) return;
    const key = animal + "_" + color;
    if (preloadedAnimals.has(key)) return;
    preloadedAnimals.add(key);
    ANIMAL_POSES.forEach((pose) => {
        preloadImage("/static/assets/" + animal + "/" + animal + "_" + color + "_" + pose + ".png");
    });
}

// Names, animals, colors, and abilities. These don't change during a match, so the
// server sends them once ("roster") instead of inside every "state" message.
let roster = {};   // user id -> {username, animal, color, is_bot, ability_name, ...}

function setRoster(players) {
    roster = {};
    (players || []).forEach((player) => { roster[player.id] = player; });
}

socket.on("roster", (data) => setRoster(data && data.players));

socket.on("state", (state) => {
    gameStatus = state.status;
    if (reconnecting && socket.connected) reconnecting = false;
    if (state.roster) setRoster(state.roster);
    // Put the roster fields back on each animal. One we don't know yet (a state that
    // arrived a moment before the roster) is skipped for this one tick.
    state.hamsters = state.hamsters
        .filter((h) => roster[h.id])
        .map((h) => Object.assign(h, roster[h.id]));
    drawHamsters(state.hamsters);
    drawItems(state.items);
    drawGrandpa(state.grandpa);
    drawHud(state);
    drawScoreboard(state.hamsters);
    handleEvents(state.events || [], state.hamsters);
    setMusicSpeed(Boolean(state.frenzy));
    world.classList.toggle("frenzy", Boolean(state.frenzy));
});

function drawHamsters(hamsters) {
    const seen = new Set();
    const now = performance.now();
    hamsters.forEach((h) => {
        seen.add(h.id);
        preloadAnimal(h.animal, h.color);
        let el = hamsterEls[h.id];
        if (!el) {
            el = makeHamster(h);
            hamsterEls[h.id] = el;
            // Place it before it joins the page, so it doesn't appear at the corner and slide in
            placeHamster(el, { x: h.x, height: h.height || 0, width: h.width });
        }
        rememberMotion(h, now);

        // Pick the right picture, e.g. /static/assets/cat/cat_gray_catch.png
        const src = "/static/assets/" + h.animal + "/" + h.animal + "_" + h.color + "_" + h.pose + ".png";
        const img = el._img;
        if (img.getAttribute("src") !== src) {
            img.setAttribute("src", src);   // only change it when the pose actually changes
        }

        if (!el.parentNode) world.appendChild(el);
        const away = h.connected === false;
        el.classList.toggle("fainted", h.fainted);
        el.classList.toggle("away", away);
        el.classList.toggle("boosted", Boolean(h.boosted));
        el.classList.toggle("pouch-open", Boolean(h.pouch_open));
        el.classList.toggle("dashing", Boolean(h.dashing));
        el.classList.toggle("slowed", Boolean(h.slowed));

        const badge = el._badge;
        if (h.stored > 0 || h.pouch_open) {
            badge.hidden = false;
            badge.textContent = String(h.stored || 0);
        } else {
            badge.hidden = true;
        }

        // A fading copy of the cat, left where it is this frame. Next frame the cat
        // has moved on, so these pile up into a short trail.
        if (h.dashing && el._placed) {
            const ghost = img.cloneNode();
            ghost.className = "dash-trail";
            ghost.style.left = el._left + "px";
            ghost.style.top = el._top + "px";
            ghost.style.width = el._w + "px";
            ghost.style.height = el._h + "px";
            world.appendChild(ghost);
            ghost.addEventListener("animationend", () => ghost.remove());
            setTimeout(() => ghost.remove(), 400);
        }
    });
    removeMissing(hamsterEls, seen);
    Object.keys(motion).forEach((id) => {
        if (!seen.has(Number(id))) {
            delete motion[id];
            delete shownOthers[id];
        }
    });
}

function makeHamster(h) {
    const el = document.createElement("div");
    el.className = "hamster" + (h.id === MY_USER_ID ? " me" : "");


    const img = document.createElement("img");
    img.className = "hamster-sprite";
    const name = document.createElement("span");
    name.className = "hamster-name";
    name.textContent = floorName(h);   // textContent = safe from XSS

    const badge = document.createElement("span");
    badge.className = "pouch-badge";
    badge.hidden = true;

    el.appendChild(img);
    el.appendChild(name);
    el.appendChild(badge);
    // Kept on the element so the 20-per-second update doesn't search for them each time
    el._img = img;
    el._badge = badge;
    return el;
}

function displayName(player) {
    return (player.is_bot ? "🤖 " : "") + player.username;
}

// The short label under each animal: the 🤖 already says it's a bot,
// so "Bot Mochi" becomes "🤖 Mochi" (long names still get cut off by CSS)
function floorName(player) {
    if (player.is_bot) return "🤖 " + player.username.replace(/^Bot /, "");
    return player.username;
}

function drawItems(items) {
    const seen = new Set();
    const now = performance.now();
    items.forEach((item) => {
        seen.add(item.id);
        let el = itemEls[item.id];
        if (!el) {
            el = makeItem(item);
            itemEls[item.id] = el;
        }
        noteItemMotion(item, now);
        if (!el.parentNode) {
            placeItem(el, itemTrack[item.id]);   // position before it joins, so it doesn't slide in
            world.appendChild(el);
        }
    });
    Object.keys(itemEls).forEach((id) => {
        if (!seen.has(Number(id))) {
            itemEls[id].remove();
            delete itemEls[id];
            delete itemTrack[id];
        }
    });
}

function noteItemMotion(item, now) {
    let track = itemTrack[item.id];
    if (!track) {
        itemTrack[item.id] = {
            x: item.x, y: item.y, vx: 0, vy: 0,
            updated: now, errX: 0, errY: 0, shownX: item.x, shownY: item.y,
        };
        return;
    }
    // Where it's drawn right now. A new snapshot must not teleport it;
    // the difference is an error that the animation frame eases away.
    const elapsed = Math.min(COAST_SECONDS, Math.max(0, (now - track.updated) / 1000));
    const shownX = track.x + track.vx * elapsed + track.errX;
    const shownY = track.y + track.vy * elapsed + track.errY;
    const dt = (now - track.updated) / 1000;
    if (dt > 0.001 && dt < 0.5) {
        const vx = (item.x - track.x) / dt;
        const vy = (item.y - track.y) / dt;
        // A bark tug jumps sideways in one tick. That isn't a lasting speed.
        track.vx = Math.abs(vx) > 250 ? 0 : vx;
        track.vy = Math.abs(vy) > 800 ? 0 : vy;
    } else if (dt >= 0.5) {
        track.vx = 0;
        track.vy = 0;
    }
    track.x = item.x;
    track.y = item.y;
    track.updated = now;
    track.errX = shownX - item.x;
    track.errY = shownY - item.y;
    track.shownX = shownX;
    track.shownY = shownY;
}

function placeItem(el, track) {
    el.style.transform = "translate(" + (track.shownX - ITEM_SIZE / 2) + "px, " +
        (track.shownY - ITEM_SIZE / 2) + "px)";
}

// Server item types (game/rooms.py) don't match the filenames in static/assets/items/.
const ITEM_FILES = {
    seed: "sunflower_seed",
    golden_seed: "golden_sunflower_seed",
    pepper: "chili_pepper",
    cheese: "cheese",
    carrot: "carrot",
    fork: "fork",
    slipper: "slipper",
    chicken: "golden_fried_chicken",
};
// Golden seeds and the chicken are rare, so they were often loaded for the first
// time mid-round, right when they mattered most.
Object.values(ITEM_FILES).forEach((file) => preloadImage("/static/assets/items/" + file + ".png"));

function makeItem(item) {
    const el = document.createElement("div");
    el.className = "item " + item.type;   // e.g. "item chicken", so CSS can make it sparkle
    const img = document.createElement("img");
    img.src = "/static/assets/items/" + ITEM_FILES[item.type] + ".png";
    el.appendChild(img);
    return el;
}

function removeMissing(elements, seenIds) {
    Object.keys(elements).forEach((id) => {
        if (!seenIds.has(Number(id))) {
            elements[id].remove();
            delete elements[id];
        }
    });
}

const hudText = {};

function setText(id, text) {
    if (hudText[id] === text) return;
    hudText[id] = text;
    const el = document.getElementById(id);
    if (el) el.textContent = text;
}

function drawHud(state) {
    setText("round-text",
        "Round " + state.round + " / " + state.total_rounds +
        (state.frenzy ? "  ·  2×" : ""));
    setText("timer-text",
        state.status === "playing" ? "⏱ " + Math.ceil(state.time_left) : "");

    const me = state.hamsters.find((h) => h.id === MY_USER_ID);
    if (me) {
        const hearts = Math.max(0, Math.min(3, me.hearts));
        setText("my-hearts", "❤️".repeat(hearts) + "🤍".repeat(3 - hearts));
        drawAbilityHud(me);
    }

    if (state.status === "countdown") {
        const secondsLeft = Math.ceil(state.time_left);
        const key = state.round + ":" + secondsLeft;
        if (key !== countdownKey) {
            countdownKey = key;
            showOverlay("Round " + state.round + "<br><big>" + secondsLeft + "</big>");
            if (secondsLeft !== lastCountdownNumber && secondsLeft <= 3 && secondsLeft > 0) {
                playSound("tick");
            }
            lastCountdownNumber = secondsLeft;
        }
    } else if (state.status === "playing") {
        countdownKey = "";
        if (lastStatus === "countdown") playSound("go");
        hideOverlay();
    } else {
        countdownKey = "";
    }
    lastStatus = state.status;
}

let lastStatus = null;
let lastCountdownNumber = null;
let countdownKey = "";
let abilityStatusClass = "";
let abilityMeter = "";

function drawAbilityHud(me) {
    const hud = document.getElementById("ability-hud");
    if (!me.ability_name) {
        if (!hud.hidden) hud.hidden = true;
        return;
    }
    if (hud.hidden) hud.hidden = false;
    setText("ability-icon", me.ability_icon || "");
    setText("ability-name", me.ability_name);
    if (me.ability_icon) setText("ability-btn", me.ability_icon);

    const left = me.cooldown_left || 0;
    const total = me.cooldown_total || 1;
    const status = document.getElementById("ability-status");
    const fill = document.getElementById("ability-meter-fill");
    if (left <= 0) {
        setText("ability-status", "Ready");
        if (abilityStatusClass !== "ability-status ready") {
            abilityStatusClass = "ability-status ready";
            status.className = abilityStatusClass;
        }
        if (abilityMeter !== "100%") {
            abilityMeter = "100%";
            fill.style.width = abilityMeter;
        }
    } else {
        setText("ability-status", left.toFixed(1) + "s");
        if (abilityStatusClass !== "ability-status") {
            abilityStatusClass = "ability-status";
            status.className = abilityStatusClass;
        }
        const width = Math.max(0, 100 * (1 - left / total)) + "%";
        if (abilityMeter !== width) {
            abilityMeter = width;
            fill.style.width = width;
        }
    }
}

function drawScoreboard(hamsters) {
    const board = document.getElementById("scoreboard");
    const ranked = [...hamsters].sort((a, b) =>
        (b.total_score + b.round_score) - (a.total_score + a.round_score));
    const key = ranked.map((h) =>
        h.id + ":" + (h.total_score + h.round_score) + ":" + (h.connected === false ? "0" : "1")
    ).join("|");
    if (key === hudText.scoreboard) return;
    hudText.scoreboard = key;
    board.innerHTML = "";
    ranked.forEach((h) => {
        const li = document.createElement("li");
        const away = h.connected === false;
        li.textContent = displayName(h) + (away ? " (away)" : "") + ": " +
            (h.total_score + h.round_score);
        if (h.id === MY_USER_ID) li.classList.add("me");
        if (away) li.classList.add("away");
        board.appendChild(li);
    });
}

// ---------- Round and game results ----------
socket.on("round_over", (data) => {
    showOverlay("Round over!<br>" + standingsHtml(data.standings));
    playSound("round_over");
});

socket.on("player_left", (data) => {
    const names = data.usernames || [];
    if (!names.length) return;
    const note = document.getElementById("leave-notice");
    note.hidden = false;
    note.textContent = leftMessage(names);
    clearTimeout(note._timer);
    note._timer = setTimeout(() => { note.hidden = true; }, 4000);
});

function leftMessage(names) {
    if (names.length === 1) return names[0] + " left the game";
    return names.slice(0, -1).join(", ") + " and " + names[names.length - 1] + " left the game";
}

const rematchAsks = new Set();
let currentHostId = null;
let hostLeft = false;

socket.on("game_over", (data) => {
    gameStatus = "over";
    hideBanner();
    rematchAsks.clear();
    currentHostId = data.host_id;
    hostLeft = Boolean(data.host_left);
    showOverlay('<div id="podium-root">' + podiumHtml(data.standings) + "</div>" +
        '<p class="overlay-note">Same players, settings, and bots.</p>' +
        '<div class="overlay-actions">' +
            '<button class="button" id="rematch-btn" type="button">Rematch</button>' +
            '<button class="button secondary" id="leave-match-btn" type="button">Back to lobby</button>' +
        "</div>" +
        '<p class="overlay-note" id="host-left-note" hidden></p>' +
        '<p class="overlay-note" id="rematch-asks"></p>');
    overlay.classList.add("results");
    applyHostLeft();
    document.getElementById("rematch-btn").addEventListener("click", () => {
        socket.emit("rematch");
    });
    document.getElementById("leave-match-btn").addEventListener("click", () => {
        const button = document.getElementById("leave-match-btn");
        button.disabled = true;
        let left = false;
        const go = () => {
            if (left) return;
            left = true;
            window.location.href = LOBBY_URL;
        };
        socket.emit("leave_room", go);
        setTimeout(go, 500);
    });
    playSound("victory");
    stopMusic();
    confetti(90);
    setTimeout(() => confetti(60), 1200);
});

socket.on("host_left", (data) => {
    if (!data || data.host_id == null) return;
    currentHostId = data.host_id;
    hostLeft = true;
    const root = document.getElementById("podium-root");
    if (root && data.standings) root.innerHTML = podiumHtml(data.standings);
    applyHostLeft();
});

function applyHostLeft() {
    const note = document.getElementById("host-left-note");
    if (!note) return;
    if (!hostLeft) {
        note.hidden = true;
        note.textContent = "";
        return;
    }
    note.hidden = false;
    note.textContent = currentHostId === MY_USER_ID
        ? "The host has left. You're the host now."
        : "The host has left.";
}

socket.on("rematch_requested", (data) => {
    const name = data && data.username;
    if (!name) return;
    rematchAsks.add(name);
    const note = document.getElementById("rematch-asks");
    if (!note) return;
    const names = [...rematchAsks];
    note.textContent = names.length === 1
        ? names[0] + " wants a rematch"
        : names.slice(0, -1).join(", ") + " and " + names[names.length - 1] + " want a rematch";
});

socket.on("return_to_lobby", (data) => {
    keepSeat = true;
    const code = (data && data.code) || ROOM_CODE;
    window.location.href = LOBBY_URL + "?room=" + encodeURIComponent(code);
});

function standingsHtml(standings) {
    return "<ol>" + standings.map((p) =>
        "<li>" + escapeName(p) + " - " + p.total_score + "</li>").join("") + "</ol>";
}

function escapeName(player) {
    return (player.is_bot ? "🤖 " : "") + escapeHtml(player.username);
}

function escapeHtml(text) {
    // Usernames go inside innerHTML here, so escape them first
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function showOverlay(html) {
    overlay.innerHTML = html;
    overlay.classList.add("visible");
    overlay.classList.remove("results");
}

function hideOverlay() {
    overlay.classList.remove("visible");
}

// A dropped socket. Sits above the game, and doesn't replace the countdown or the podium.
function showReconnect(on) {
    let note = document.getElementById("reconnect-notice");
    if (!note) {
        note = document.createElement("p");
        note.id = "reconnect-notice";
        note.className = "leave-notice";
        document.querySelector(".game-layout").insertBefore(note, document.getElementById("game-frame"));
    }
    note.hidden = !on;
    note.textContent = "Reconnecting… you'll get your animal back";
}

// ---------- Grandpa ----------
const grandpaEl = document.getElementById("grandpa");
const GRANDPA_WIDTH = 116;   // keep the same as .grandpa width in game.css
let grandpaTrack = null;     // last server x, speed, and where he's drawn

// Moving him with "left" made the browser redo the page layout every frame.
// The separate CSS "translate" property moves him without that, and doesn't fight
// the rise/wobble animations, which use "transform".
const CAN_TRANSLATE = "translate" in grandpaEl.style;
function placeGrandpa(x) {
    const left = x - GRANDPA_WIDTH / 2;
    if (CAN_TRANSLATE) {
        grandpaEl.style.translate = left + "px 0";
    } else {
        grandpaEl.style.left = left + "px";
    }
}

// Show him where the server says he is, or lower him back behind the table.
// The animation frame moves him between snapshots (see renderGrandpa).
function drawGrandpa(grandpa) {
    if (grandpa) {
        noteGrandpaMotion(grandpa, performance.now());
        grandpaEl.classList.remove("leaving");
        grandpaEl.classList.add("visible");
    } else if (grandpaEl.classList.contains("visible") && !grandpaEl.classList.contains("leaving")) {
        grandpaTrack = null;
        grandpaEl.classList.add("leaving");
        setTimeout(() => grandpaEl.classList.remove("visible", "leaving"), 300);
    }
}

function noteGrandpaMotion(grandpa, now) {
    if (!grandpaTrack) {
        grandpaTrack = { x: grandpa.x, vx: 0, updated: now, errX: 0 };
        placeGrandpa(grandpa.x);
        return;
    }
    const elapsed = Math.min(COAST_SECONDS, Math.max(0, (now - grandpaTrack.updated) / 1000));
    const shownX = grandpaTrack.x + grandpaTrack.vx * elapsed + grandpaTrack.errX;
    const dt = (now - grandpaTrack.updated) / 1000;
    if (dt > 0.001 && dt < 0.5) {
        const vx = (grandpa.x - grandpaTrack.x) / dt;
        grandpaTrack.vx = Math.abs(vx) > 700 ? 0 : vx;
    } else if (dt >= 0.5) {
        grandpaTrack.vx = 0;
    }
    grandpaTrack.x = grandpa.x;
    grandpaTrack.updated = now;
    grandpaTrack.errX = shownX - grandpa.x;
}

// Blink animation (frame file + how long to show it, from timing.json)
const GRANDPA_FRAMES = [
    ["grandpa_00.png", 2600],
    ["grandpa_01.png", 38],
    ["grandpa_02.png", 34],
    ["grandpa_03.png", 70],
    ["grandpa_04.png", 42],
    ["grandpa_05.png", 48],
    ["grandpa_06.png", 120],
];
GRANDPA_FRAMES.forEach(([file]) => {
    new Image().src = "/static/assets/grandpa/" + file;   // preload, so blinking doesn't flicker
});

let grandpaFrame = 0;
function nextGrandpaFrame() {
    const [file, duration] = GRANDPA_FRAMES[grandpaFrame];
    grandpaEl.src = "/static/assets/grandpa/" + file;
    grandpaFrame = (grandpaFrame + 1) % GRANDPA_FRAMES.length;   // loop back to frame 0
    setTimeout(nextGrandpaFrame, duration);
}
nextGrandpaFrame();

// ---------- Events: popups, banners, shakes, and sounds ----------
// The server lists what happened this tick in state.events, e.g.
//   {type: "catch", id: 3, x: 412, item: "cheese", points: 3}
function handleEvents(events, hamsters) {
    events.forEach((e) => {
        const isMe = e.id === MY_USER_ID;

        if (e.type === "catch") {
            const big = e.points >= 10;
            popup(e.x, "+" + e.points, (big ? "big " : "") + (isMe ? "mine" : ""));
            chomp(e.id);
            if (isMe) playSound(big ? "golden" : "catch");

        } else if (e.type === "hit") {
            if (e.fainted) {
                popup(e.x, e.lost ? "😵 -" + e.lost : "😵", "bad big");
                if (isMe) {
                    playSound("faint");
                    shake();
                }
            } else {
                popup(e.x, "-❤️", "bad");
                if (isMe) playSound("hit");
            }

        } else if (e.type === "grandpa_arrives") {
            showBanner("👴 Grandpa's sneaking snacks!", "", 2200);
            playSound("grandpa");
            shake();

        } else if (e.type === "frenzy_start") {
            showBanner("🍽️ Dinner's served!", "frenzy", 2600);
            playSound("frenzy");
            shake();

        } else if (e.type === "chicken_dropped") {
            playSound("whistle");

        } else if (e.type === "chicken_caught") {
            const who = e.username === myUsername(hamsters) ? "You" : e.username;
            showBanner("🍗 " + who + " got the fried chicken! Speed boost!", "gold", 2600);
            playSound("chicken");

        } else if (e.type === "chicken_missed") {
            showBanner("🍗 The chicken hit the floor... nobody got it!", "", 2000);

        } else if (e.type === "pouch_open") {
            popup(e.x, "POUCH!", "");
            playSound("pouch_open");

        } else if (e.type === "store") {
            popup(e.x, "stored", "");

        } else if (e.type === "pouch_bank") {
            popup(e.x, "+" + e.points, "big");
            playSound("pouch_bank");

        } else if (e.type === "pouch_drop") {
            popup(e.x, "dropped", "bad");

        } else if (e.type === "pounce") {
            playSound("pounce");

        } else if (e.type === "bark") {
            popup(e.x, "BARK!", "big");
            playSound("bark");
            spawnBarkRing(e.x, e.radius);

        } else if (e.type === "slowed") {
            playSound("slowed");

        } else if (e.type === "jump") {
            if (isMe) playSound("jump");

        } else if (e.type === "bounce") {
            chomp(e.under);   // whoever got landed on gets squished a little
            if (isMe || e.under === MY_USER_ID) playSound("bounce");
        }
    });
}

// Squash-and-bounce whoever caught the food
function restartClass(el, className) {
    // Dropping and re-adding on the next frame restarts the animation.
    // Reading offsetWidth here used to force a layout in the middle of a catch.
    el.classList.remove(className);
    requestAnimationFrame(() => {
        if (el.isConnected) el.classList.add(className);
    });
}

function chomp(id) {
    const el = hamsterEls[id];
    if (!el) return;
    restartClass(el, "chomp");
}

function spawnBarkRing(x, radius) {
    const ring = document.createElement("div");
    ring.className = "bark-ring";
    const size = (radius || 140) * 2;
    ring.style.width = size + "px";
    ring.style.height = size + "px";
    ring.style.left = (x - size / 2) + "px";
    ring.style.top = (FLOOR_Y - size / 2) + "px";
    world.appendChild(ring);
    ring.addEventListener("animationend", () => ring.remove());
}

function myUsername(hamsters) {
    const me = hamsters.find((h) => h.id === MY_USER_ID);
    return me ? me.username : null;
}

function popup(x, text, extraClass) {
    const el = document.createElement("div");
    el.className = "popup " + (extraClass || "");
    el.textContent = text;
    el.style.left = x + "px";
    el.style.top = (FLOOR_Y - 70) + "px";
    world.appendChild(el);
    el.addEventListener("animationend", () => el.remove());
}

const banner = document.getElementById("banner");
function showBanner(text, extraClass, ms) {
    banner.textContent = text;   // textContent, because usernames can be in it (XSS)
    banner.className = "banner show " + (extraClass || "");
    clearTimeout(banner._timer);
    banner._timer = setTimeout(hideBanner, ms);
}

function hideBanner() {
    banner.className = "banner";
}

function shake() {
    restartClass(document.getElementById("game-frame"), "shake");
}

// ---------- Podium ending ----------
function joinedNames(players) {
    const names = players.map(escapeName);
    if (names.length <= 1) return names[0] || "";
    if (names.length === 2) return names[0] + " and " + names[1];
    return names.slice(0, -1).join(", ") + ", and " + names[names.length - 1];
}

function podiumHtml(standings) {
    if (!standings.length) return "";
    const winners = standings.filter((p) => p.placement === 1);
    const title = winners.length > 1
        ? joinedNames(winners) + " tie!"
        : escapeName(winners[0] || standings[0]) + " wins!";
    let html = '<div class="podium-title">🏆 ' + title + "</div>";

    // 2nd on the left, 1st in the middle, 3rd on the right
    html += '<div class="podium">';
    [standings[1], standings[0], standings[2]].forEach((p) => {
        if (!p) return;
        const pose = p.placement === 1 ? "catch" : "idle";
        html += '<div class="podium-spot place-' + p.placement + '">' +
            '<img class="podium-sprite" alt="" src="/static/assets/' + p.animal + "/" +
                p.animal + "_" + p.color + "_" + pose + '.png">' +
            '<div class="podium-name">' + escapeName(p) + "</div>" +
            '<div class="podium-score">' + p.total_score + " pts</div>" +
            '<div class="podium-block">' + p.placement + "</div>" +
            "</div>";
    });
    html += "</div>";

    // Anyone in 4th place or lower gets a simple list
    const rest = standings.slice(3);
    if (rest.length) {
        html += '<ol class="podium-rest" start="4">' + rest.map((p) =>
            "<li>" + p.placement + ". " + escapeName(p) + " - " + p.total_score + "</li>"
        ).join("") + "</ol>";
    }
    return html;
}

const CONFETTI_COLORS = ["#ffd34d", "#f29f4b", "#ff6b9a", "#7fd1ae", "#7fb3ff", "#ffffff"];

function confetti(count) {
    for (let i = 0; i < count; i++) {
        const piece = document.createElement("div");
        piece.className = "confetti";
        piece.style.left = Math.random() * WORLD_WIDTH + "px";
        piece.style.background = CONFETTI_COLORS[Math.floor(Math.random() * CONFETTI_COLORS.length)];
        piece.style.animationDuration = (2.2 + Math.random() * 2) + "s";
        piece.style.animationDelay = (Math.random() * 0.8) + "s";
        piece.style.setProperty("--drift", (Math.random() * 160 - 80) + "px");
        piece.style.setProperty("--spin", (Math.random() * 720 - 360) + "deg");
        world.appendChild(piece);
        piece.addEventListener("animationend", () => piece.remove());
    }
}

// ---------- Sound effects ----------
// Made with the browser's Web Audio API, so there are no sound files to load.
// Each sound is a few short notes: [frequency in Hz, start time, length, wave type].
const SOUNDS = {
    tick:       [[660, 0, 0.08, "square"]],
    go:         [[880, 0, 0.1, "square"], [1320, 0.1, 0.18, "square"]],
    catch:      [[600, 0, 0.07, "sine", 900]],
    golden:     [[880, 0, 0.07, "triangle"], [1109, 0.07, 0.07, "triangle"],
                 [1319, 0.14, 0.07, "triangle"], [1760, 0.21, 0.15, "triangle"]],
    hit:        [[220, 0, 0.18, "triangle", 110], [90, 0, 0.12, "square"]],
    faint:      [[700, 0, 0.6, "sine", 150]],
    grandpa:    [[392, 0, 0.14, "triangle"], [523, 0.15, 0.14, "triangle"], [659, 0.3, 0.25, "triangle"]],
    frenzy:     [[523, 0, 0.07, "square"], [659, 0.07, 0.07, "square"],
                 [784, 0.14, 0.07, "square"], [1047, 0.21, 0.07, "square"],
                 [1319, 0.28, 0.22, "square"]],
    whistle:    [[1400, 0, 0.35, "sine", 600]],
    chicken:    [[523, 0, 0.1, "square"], [659, 0.1, 0.1, "square"],
                 [784, 0.2, 0.1, "square"], [1047, 0.3, 0.3, "square"]],
    round_over: [[659, 0, 0.12, "triangle"], [784, 0.12, 0.12, "triangle"], [988, 0.24, 0.3, "triangle"]],
    pouch_open: [[494, 0, 0.08, "sine"], [659, 0.09, 0.14, "sine"]],
    pouch_bank: [[784, 0, 0.08, "triangle"], [988, 0.09, 0.08, "triangle"], [1175, 0.18, 0.18, "triangle"]],
    pounce:     [[220, 0, 0.06, "triangle", 880], [440, 0.06, 0.12, "sine"]],
    bark:       [[180, 0, 0.1, "square"], [120, 0.08, 0.16, "triangle"], [90, 0.18, 0.14, "square"]],
    slowed:     [[392, 0, 0.16, "sine", 196]],
    jump:       [[300, 0, 0.14, "sine", 700]],
    bounce:     [[500, 0, 0.1, "triangle", 900], [700, 0.08, 0.08, "triangle", 1100]],
    victory:    [[523, 0, 0.12, "square"], [659, 0.12, 0.12, "square"], [784, 0.24, 0.12, "square"],
                 [1047, 0.36, 0.25, "square"], [784, 0.62, 0.12, "square"], [1047, 0.74, 0.5, "square"]],
};

let audioContext = null;
let muted = false;
try {
    muted = localStorage.getItem("muted") === "1";
} catch (error) {
    // Some browsers block storage; sound just starts on
}

function getAudio() {
    if (!audioContext) {
        const AudioContextClass = window.AudioContext || window.webkitAudioContext;
        if (!AudioContextClass) return null;
        audioContext = new AudioContextClass();
    }
    // Browsers only allow sound after the player has pressed a key or clicked
    if (audioContext.state === "suspended") audioContext.resume();
    return audioContext;
}

const SOUND_FILES = {
    pouch_open: "/static/assets/sounds/hamster_pouch.mp3",   // hamster's Cheek Pouch
    pounce:     "/static/assets/sounds/cat_pounce.mp3",      // cat's Pounce (e.g. a meow)
    bark:       "/static/assets/sounds/dog_bark.mp3",        // dog's Bark
};
const SOUND_FILE_VOLUME = 0.5;   // 0 = silent, 1 = full volume
const loadedSoundFiles = {};      // sound name -> decoded audio, once it's loaded

function loadSoundFiles() {
    const ctx = getAudio();
    if (!ctx) return;
    Object.entries(SOUND_FILES).forEach(([name, url]) => {
        fetch(url)
            .then((response) => {
                if (!response.ok) throw new Error("no file");   // not added yet: keep the beep
                return response.arrayBuffer();
            })
            .then((data) => ctx.decodeAudioData(data))
            .then((audio) => { loadedSoundFiles[name] = audio; })
            .catch(() => {});
    });
}

function playSoundFile(ctx, name) {
    const source = ctx.createBufferSource();
    const volume = ctx.createGain();
    source.buffer = loadedSoundFiles[name];
    volume.gain.value = SOUND_FILE_VOLUME;
    source.connect(volume).connect(ctx.destination);
    source.start();
}

function playSound(name) {
    if (muted || !SOUNDS[name]) return;
    const ctx = getAudio();
    if (!ctx || ctx.state !== "running") return;
    if (loadedSoundFiles[name]) {
        playSoundFile(ctx, name);
        return;
    }
    const start = ctx.currentTime;
    SOUNDS[name].forEach(([freq, delay, length, wave, slideTo]) => {
        const osc = ctx.createOscillator();
        const volume = ctx.createGain();
        osc.type = wave;
        osc.frequency.setValueAtTime(freq, start + delay);
        if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, start + delay + length);
        volume.gain.setValueAtTime(wave === "square" ? 0.05 : 0.15, start + delay);
        volume.gain.exponentialRampToValueAtTime(0.0001, start + delay + length);
        osc.connect(volume).connect(ctx.destination);
        osc.start(start + delay);
        osc.stop(start + delay + length + 0.02);
    });
}

const soundBtn = document.getElementById("sound-btn");
function updateSoundButton() {
    soundBtn.textContent = muted ? "🔇" : "🔊";
}

soundBtn.addEventListener("click", () => {
    muted = !muted;
    try {
        localStorage.setItem("muted", muted ? "1" : "0");
    } catch (error) {
        // ignore
    }
    updateSoundButton();

    if (muted) {
        stopMusic();
    } else {
        startMusic();
    }

    soundBtn.blur();   // so the spacebar/arrow keys don't keep "clicking" it
});
updateSoundButton();

// Unlock sound on the first key press or tap
document.addEventListener("keydown", getAudio, { once: true });
document.addEventListener("pointerdown", getAudio, { once: true });
loadSoundFiles();

// ---------- Background music ----------
const bgm = document.getElementById("bgm");
const MUSIC_VOLUME = 0.15;   // 0 = silent, 1 = full volume. Keep it quiet!
const FRENZY_MUSIC_RATE = 1.4;   // the kitchen theme speeds up during frenzy
if (bgm) bgm.volume = MUSIC_VOLUME;

function setMusicSpeed(frenzy) {
    if (!bgm) return;
    const rate = frenzy ? FRENZY_MUSIC_RATE : 1;
    if (bgm.playbackRate !== rate) bgm.playbackRate = rate;
}

function startMusic() {
    if (muted || !bgm) return;
    bgm.play().catch(() => {});   // the browser may block it until the first key press
}

function stopMusic() {
    if (!bgm) return;
    bgm.pause();
}

// Browsers block sound until the player presses a key or taps, so try now and again then
startMusic();
document.addEventListener("keydown", startMusic, { once: true });
document.addEventListener("pointerdown", startMusic, { once: true });


// ---------- Where animals are drawn ----------
// JUMP_VELOCITY and GRAVITY must match game/rooms.py, or your jump won't line up
// with the server and it'll keep getting corrected.
const JUMP_VELOCITY = 520;
const GRAVITY = 1600;
const PREDICT_STEP = 0.05;   // one server tick. Same step the jump math in rooms.py uses.
const INTERP_DELAY = 100;   // other animals are drawn this many ms in the past
const COAST_SECONDS = 0.15; // keep moving this long when a snapshot is late
const SELF_GLIDE = 50;      // your dash still glides, it just isn't predicted from the keys
const MAX_REPLAY = 0.4;     // don't simulate more than this ahead of the last server update

let inputSeq = 0;
let sentInputs = [];        // {seq, t, jump} the server hasn't confirmed yet
let rtt = 30;
let selfSnap = null;        // last server copy of my animal
let shownSelf = null;       // what's on screen after a quiet correction
const motion = {};          // user id -> recent positions, for gliding
const shownOthers = {};     // user id -> smoothed draw position for everyone else

function rememberMotion(h, t) {
    let buf = motion[h.id];
    if (!buf) buf = motion[h.id] = [];
    const last = buf[buf.length - 1];
    // Round start teleports everyone back to their spots. Don't glide across the kitchen.
    if (last && Math.abs(h.x - last.x) > 200) buf.length = 0;
    const stamp = last && t <= last.t ? last.t + 1 : t;
    buf.push({ t: stamp, x: h.x, height: h.height || 0, width: h.width });
    const keep = stamp - 1500;
    while (buf.length > 2 && buf[0].t < keep) buf.shift();

    if (h.id !== MY_USER_ID) return;
    noteAck(h.input_seq || 0);
    selfSnap = {
        x: h.x,
        height: h.height || 0,
        vy: h.vy || 0,
        width: h.width,
        speed: h.speed || 0,
        fainted: Boolean(h.fainted),
        connected: h.connected !== false,
        dashing: Boolean(h.dashing),
        locked: Boolean(h.locked),
        tArrival: t,
    };
}

function noteAck(seq) {
    // A seq higher than anything this page has sent is from before a rejoin. Ignore it.
    if (seq < 1 || seq > inputSeq) return;
    let ackedAt = null;
    sentInputs = sentInputs.filter((input) => {
        if (input.seq <= seq) {
            ackedAt = input.t;
            return false;
        }
        return true;
    });
    if (ackedAt != null) {
        const sample = performance.now() - ackedAt;
        if (sample > 0 && sample < 2000) rtt = rtt * 0.75 + sample * 0.25;
    }
}

function canSteer() {
    const snap = selfSnap;
    return gameStatus === "playing" && snap && snap.connected && !snap.fainted
        && !snap.dashing && !snap.locked;
}

// Where I should be right now: the server position, plus the keys it hasn't
// confirmed yet and the sliver of time since that update was sent.
function predictSelf(now) {
    const snap = selfSnap;
    if (!snap) return null;
    if (gameStatus !== "playing" || snap.fainted || !snap.connected) {
        return { x: snap.x, height: snap.height, width: snap.width };
    }

    const sinceArrival = Math.max(0, (now - snap.tArrival) / 1000);
    const oneWay = rtt / 2000;
    let oldestMove = 0;
    let pendingJump = null;
    sentInputs.forEach((input) => {
        const age = (now - input.t) / 1000;
        if (input.jump) {
            if (!pendingJump || input.t < pendingJump.t) pendingJump = input;
        } else if (age > oldestMove) {
            oldestMove = age;
        }
    });
    const lead = Math.min(MAX_REPLAY, Math.max(sinceArrival + oneWay, oldestMove));

    let x = snap.x;
    if (canSteer()) {
        let dir = 0;
        if (keys.left) dir -= 1;
        if (keys.right) dir += 1;
        x += dir * snap.speed * lead;
        const half = snap.width / 2;
        if (x < half) x = half;
        if (x > WORLD_WIDTH - half) x = WORLD_WIDTH - half;
    }

    let height = snap.height;
    const serverAirborne = snap.height > 0 || snap.vy > 0;
    if (pendingJump && !serverAirborne && canSteer()) {
        const jumpAge = Math.min(MAX_REPLAY, (now - pendingJump.t) / 1000);
        height = jumpHeight(jumpAge);
    } else {
        height = coastHeight(snap.height, snap.vy, Math.min(MAX_REPLAY, sinceArrival + oneWay));
    }
    return { x: x, height: height, width: snap.width };
}

function jumpHeight(t) {
    // Launch, then the same gravity step the server uses, so the hop isn't a different height.
    return coastHeight(0, JUMP_VELOCITY, t);
}

function coastHeight(height, vy, t) {
    let h = height;
    let v = vy;
    let left = t;
    while (left > 1e-6) {
        const dt = Math.min(PREDICT_STEP, left);
        if (h > 0 || v > 0) {
            v -= GRAVITY * dt;
            h += v * dt;
            if (h <= 0) {
                h = 0;
                v = 0;
            }
        }
        left -= dt;
    }
    return h;
}

// Glide toward the predicted spot. Snapping onto it made every bot shove and
// every server tick look like a teleport, which is awful on a fast connection.
// A round reset is the one case that should still jump.
function glide(current, target, dt, rate) {
    const delta = target - current;
    if (Math.abs(delta) < 0.4) return target;
    return current + delta * (1 - Math.exp(-rate * dt));
}

function presentSelf(pred, dt) {
    if (!shownSelf) {
        shownSelf = { x: pred.x, height: pred.height };
        return pred;
    }
    const dx = pred.x - shownSelf.x;
    if (Math.abs(dx) > 180 || gameStatus !== "playing") {
        shownSelf.x = pred.x;
        shownSelf.height = pred.height;
    } else {
        // Soft enough that walking into a bot nudges you, tight enough that a
        // laggy keypress still shows up within a couple of frames.
        shownSelf.x = glide(shownSelf.x, pred.x, dt, 14);
        shownSelf.height = glide(shownSelf.height, pred.height, dt, 28);
    }
    if (shownSelf.height < 0) shownSelf.height = 0;
    return { x: shownSelf.x, height: shownSelf.height, width: pred.width };
}

function presentOther(id, target, dt) {
    let shown = shownOthers[id];
    if (!shown || Math.abs(target.x - shown.x) > 180) {
        shown = { x: target.x, height: target.height, width: target.width };
        shownOthers[id] = shown;
        return shown;
    }
    shown.x = glide(shown.x, target.x, dt, 16);
    shown.height = glide(shown.height, target.height, dt, 16);
    shown.width = glide(shown.width, target.width, dt, 10);
    return shown;
}

function poseForSelf(now, dt) {
    const pred = predictSelf(now);
    if (!pred) return null;
    const jumping = sentInputs.some((input) => input.jump);
    if (gameStatus === "playing" && (canSteer() || jumping)) {
        return presentSelf(pred, dt);
    }
    const sampled = sampleMotion(MY_USER_ID, now - SELF_GLIDE);
    if (!sampled) return pred;
    shownSelf = { x: sampled.x, height: sampled.height };
    return sampled;
}

function sampleMotion(id, t) {
    const buf = motion[id];
    if (!buf || !buf.length) return null;
    const first = buf[0];
    const last = buf[buf.length - 1];
    if (buf.length === 1 || t <= first.t) return first;
    if (t >= last.t) {
        const prev = buf[buf.length - 2];
        const span = (last.t - prev.t) / 1000;
        const extra = Math.min(COAST_SECONDS, (t - last.t) / 1000);
        const vx = span > 0 ? (last.x - prev.x) / span : 0;
        const vh = span > 0 ? (last.height - prev.height) / span : 0;
        return {
            x: last.x + vx * extra,
            height: Math.max(0, last.height + vh * extra),
            width: last.width,
        };
    }
    for (let i = 1; i < buf.length; i++) {
        if (buf[i].t >= t) {
            const a = buf[i - 1];
            const b = buf[i];
            const u = (t - a.t) / (b.t - a.t || 1);
            return {
                x: a.x + (b.x - a.x) * u,
                height: a.height + (b.height - a.height) * u,
                width: a.width + (b.width - a.width) * u,
            };
        }
    }
    return last;
}

function placeHamster(el, pose) {
    // Moved with transform only. Setting left/top on every frame made the browser
    // redo the whole page layout 60 times a second for every animal.
    const width = pose.width;
    const body = 50 + (width - 60) * 0.3;
    const lift = pose.height > 0.5 ? pose.height : 0;
    const left = pose.x - width / 2;
    const top = FLOOR_Y + 25 - body - lift;
    // Width and height do need a layout, but they only change when the animal grows.
    if (el._w !== width) {
        el._w = width;
        el._h = body;
        el.style.width = width + "px";
        el.style.height = body + "px";
    }
    el.style.transform = "translate(" + left + "px, " + top + "px)";
    el._left = left;
    el._top = top;
    el._placed = true;
    const airborne = lift > 0;
    if (el._airborne !== airborne) {
        el._airborne = airborne;
        el.classList.toggle("airborne", airborne);
    }
}

let lastRender = performance.now();

function renderHamsters(now, dt) {
    Object.keys(hamsterEls).forEach((id) => {
        const el = hamsterEls[id];
        if (!el) return;
        let pose = Number(id) === MY_USER_ID
            ? poseForSelf(now, dt)
            : sampleMotion(Number(id), now - INTERP_DELAY);
        if (pose && Number(id) !== MY_USER_ID) pose = presentOther(Number(id), pose, dt);
        if (pose) placeHamster(el, pose);
    });
}

function renderFalling(now, dt) {
    Object.keys(itemEls).forEach((id) => {
        const el = itemEls[id];
        const track = itemTrack[id];
        if (!el || !track) return;
        const elapsed = Math.min(COAST_SECONDS, Math.max(0, (now - track.updated) / 1000));
        track.errX = glide(track.errX, 0, dt, 18);
        track.errY = glide(track.errY, 0, dt, 18);
        track.shownX = track.x + track.vx * elapsed + track.errX;
        track.shownY = track.y + track.vy * elapsed + track.errY;
        placeItem(el, track);
    });
}

function renderGrandpa(now, dt) {
    if (!grandpaTrack) return;
    const elapsed = Math.min(COAST_SECONDS, Math.max(0, (now - grandpaTrack.updated) / 1000));
    grandpaTrack.errX = glide(grandpaTrack.errX, 0, dt, 16);
    const x = grandpaTrack.x + grandpaTrack.vx * elapsed + grandpaTrack.errX;
    placeGrandpa(x);
}

function animationLoop(now) {
    const dt = Math.min(0.05, Math.max(0, (now - lastRender) / 1000));
    lastRender = now;
    renderHamsters(now, dt);
    renderFalling(now, dt);
    renderGrandpa(now, dt);
    requestAnimationFrame(animationLoop);
}
requestAnimationFrame(animationLoop);


// ---------- Input ----------
const keys = { left: false, right: false };

function sendInput() {
    // While disconnected, Socket.IO would save every key change and send them all
    // at once on reconnect. game_joined sends the keys held right then instead.
    if (!socket.connected) return;
    inputSeq += 1;
    sentInputs.push({ seq: inputSeq, t: performance.now(), jump: false });
    if (sentInputs.length > 40) sentInputs.splice(0, sentInputs.length - 40);
    socket.emit("input", { left: keys.left, right: keys.right, seq: inputSeq });
}

function requestJump() {
    if (!socket.connected) return;
    inputSeq += 1;
    sentInputs.push({ seq: inputSeq, t: performance.now(), jump: true });
    if (sentInputs.length > 40) sentInputs.splice(0, sentInputs.length - 40);
    socket.emit("jump", { seq: inputSeq });
}

function useAbility() {
    if (socket.connected) socket.emit("ability");
}

function setKey(direction, pressed) {
    if (keys[direction] !== pressed) {
        keys[direction] = pressed;
        sendInput();   // only send when something changes
    }
}

document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft" || e.key === "a" || e.key === "A") setKey("left", true);
    if (e.key === "ArrowRight" || e.key === "d" || e.key === "D") setKey("right", true);
    // Space jumps, X uses the ability. Ignore the keyboard's auto-repeat.
    if (e.key === " " || e.code === "Space") {
        if (!e.repeat) requestJump();
        e.preventDefault();
    }
    if (e.key === "x" || e.key === "X") {
        if (!e.repeat) useAbility();
    }
    if (e.key.startsWith("Arrow") || e.key === " ") e.preventDefault();   // don't scroll the page
});

document.addEventListener("keyup", (e) => {
    if (e.key === "ArrowLeft" || e.key === "a" || e.key === "A") setKey("left", false);
    if (e.key === "ArrowRight" || e.key === "d" || e.key === "D") setKey("right", false);
});

// If the window loses focus, stop moving (otherwise you'd keep running!)
window.addEventListener("blur", () => {
    setKey("left", false);
    setKey("right", false);
});

// Touch buttons for phones. Capture the pointer so a finger that slides off
// the button still sends the release. Without that, the animal keeps running.
[["left-btn", "left"], ["right-btn", "right"]].forEach(([id, direction]) => {
    const btn = document.getElementById(id);
    btn.addEventListener("pointerdown", (event) => {
        event.preventDefault();
        try { btn.setPointerCapture(event.pointerId); } catch (error) { /* already gone */ }
        setKey(direction, true);
    });
    const release = (event) => {
        try {
            if (btn.hasPointerCapture(event.pointerId)) btn.releasePointerCapture(event.pointerId);
        } catch (error) { /* already released */ }
        setKey(direction, false);
    };
    btn.addEventListener("pointerup", release);
    btn.addEventListener("pointercancel", release);
});

const jumpBtn = document.getElementById("jump-btn");
jumpBtn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    requestJump();
    jumpBtn.blur();   // so the next Space press doesn't also "click" the button
});

const abilityBtn = document.getElementById("ability-btn");
abilityBtn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    useAbility();
    abilityBtn.blur();   // so the next Space press doesn't also "click" the button
});

// ---------- Scale the 800x500 world to fit the screen ----------
function fitWorld() {
    const frame = document.getElementById("game-frame");
    const scale = frame.clientWidth / WORLD_WIDTH;
    world.style.transform = "scale(" + scale + ")";
    frame.style.height = (WORLD_HEIGHT * scale) + "px";
}
window.addEventListener("resize", fitWorld);
fitWorld();
