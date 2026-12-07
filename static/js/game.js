// game.js (owner: Arielle)
// Draws the game and sends keyboard input to the server.
//
// The SERVER runs the real game (game/rooms.py). 20 times a second it sends a
// "state" message with where every hamster and item is, and this file just
// draws it. The browser only sends what keys you're pressing.
//
// Drawing uses plain HTML elements moved with CSS. Swap the
// emoji/colored boxes for real art by changing makeHamster() and makeItem().

const socket = io();

const ITEM_SIZE = 40;
const HAMSTER_HEIGHT = 50;
const FLOOR_Y = 440;

const world = document.getElementById("world");
const overlay = document.getElementById("overlay");
const hamsterEls = {};   // user id -> element
const itemEls = {};      // item id -> element

// ---------- Connecting ----------
socket.on("connect", () => {
    socket.emit("join_game", { code: ROOM_CODE });
});

socket.on("game_error", (data) => {
    alert(data.message);
    window.location.href = LOBBY_URL;
});

// ---------- Drawing ----------
socket.on("state", (state) => {
    drawHamsters(state.hamsters);
    drawItems(state.items);
    drawHud(state);
    drawScoreboard(state.hamsters);
});

function drawHamsters(hamsters) {
    const seen = new Set();
    hamsters.forEach((h) => {
        seen.add(h.id);
        let el = hamsterEls[h.id];
        if (!el) {
            el = makeHamster(h);
            hamsterEls[h.id] = el;
        }
        el.style.left = (h.x - h.width / 2) + "px";
        el.style.width = h.width + "px";

        // Grow a little taller as they get chubbier, keeping their feet on the floor
        const height = 50 + (h.width - 60) * 0.3;
        el.style.height = height + "px";
        el.style.top = (FLOOR_Y + 25 - height) + "px";

        // Pick the right picture, e.g. /static/assets/cat/cat_gray_catch.png
        const src = "/static/assets/" + h.animal + "/" + h.animal + "_" + h.color + "_" + h.pose + ".png";
        const img = el.querySelector(".hamster-sprite");
        if (img.getAttribute("src") !== src) {
            img.setAttribute("src", src);   // only change it when the pose actually changes
        }

        if (!el.parentNode) world.appendChild(el);   // add after positioning, so it doesn't slide in
        const away = h.connected === false;
        el.classList.toggle("fainted", h.fainted);
        el.classList.toggle("away", away);
    });
    removeMissing(hamsterEls, seen);
}

function makeHamster(h) {
    const el = document.createElement("div");
    el.className = "hamster" + (h.id === MY_USER_ID ? " me" : "");


    const img = document.createElement("img");
    img.className = "hamster-sprite";
    const name = document.createElement("span");
    name.className = "hamster-name";
    name.textContent = h.username;   // textContent = safe from XSS

    el.appendChild(img);
    el.appendChild(name);
    return el;
}

function drawItems(items) {
    const seen = new Set();
    items.forEach((item) => {
        seen.add(item.id);
        let el = itemEls[item.id];
        if (!el) {
            el = makeItem(item);
            itemEls[item.id] = el;
        }
        el.style.transform = "translate(" + (item.x - ITEM_SIZE / 2) + "px, " +
                             (item.y - ITEM_SIZE / 2) + "px)";
        if (!el.parentNode) world.appendChild(el);   // add after positioning, so it doesn't slide in
    });
    removeMissing(itemEls, seen);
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
};

function makeItem(item) {
    const el = document.createElement("div");
    el.className = "item";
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

function drawHud(state) {
    document.getElementById("round-text").textContent =
        "Round " + state.round + " / " + state.total_rounds;
    document.getElementById("timer-text").textContent =
        state.status === "playing" ? "⏱ " + Math.ceil(state.time_left) : "";

    const me = state.hamsters.find((h) => h.id === MY_USER_ID);
    if (me) {
        document.getElementById("my-hearts").textContent =
            "❤️".repeat(me.hearts) + "🤍".repeat(3 - me.hearts);
    }

    if (state.status === "countdown") {
        showOverlay("Round " + state.round + "<br><big>" + Math.ceil(state.time_left) + "</big>");
    } else if (state.status === "playing") {
        hideOverlay();
    }
}

function drawScoreboard(hamsters) {
    const board = document.getElementById("scoreboard");
    board.innerHTML = "";
    [...hamsters]
        .sort((a, b) => (b.total_score + b.round_score) - (a.total_score + a.round_score))
        .forEach((h) => {
            const li = document.createElement("li");
            const away = h.connected === false;
            li.textContent = h.username + (away ? " (away)" : "") + ": " +
                (h.total_score + h.round_score);
            if (h.id === MY_USER_ID) li.classList.add("me");
            if (away) li.classList.add("away");
            board.appendChild(li);
        });
}

// ---------- Round and game results ----------
socket.on("round_over", (data) => {
    showOverlay("Round over!<br>" + standingsHtml(data.standings));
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

socket.on("game_over", (data) => {
    const winner = data.standings[0];
    showOverlay("🏆 " + escapeHtml(winner.username) + " wins!<br>" +
                standingsHtml(data.standings) +
                '<br><a class="button" href="' + LOBBY_URL + '">Back to lobby</a>');
});

function standingsHtml(standings) {
    return "<ol>" + standings.map((p) =>
        "<li>" + escapeHtml(p.username) + " - " + p.total_score + "</li>").join("") + "</ol>";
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
}

function hideOverlay() {
    overlay.classList.remove("visible");
}

// ---------- Input ----------
const keys = { left: false, right: false };

function sendInput() {
    socket.emit("input", { left: keys.left, right: keys.right });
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
    if (e.key.startsWith("Arrow")) e.preventDefault();   // don't scroll the page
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

// Touch buttons for phones
[["left-btn", "left"], ["right-btn", "right"]].forEach(([id, direction]) => {
    const btn = document.getElementById(id);
    btn.addEventListener("pointerdown", () => setKey(direction, true));
    btn.addEventListener("pointerup", () => setKey(direction, false));
    btn.addEventListener("pointerleave", () => setKey(direction, false));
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
