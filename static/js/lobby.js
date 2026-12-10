// lobby.js (owner: Teammate B)
// Talks to the server with Socket.IO. The basic events already work;
// Teammate B: add the host settings controls and make it look nice.
//
// Pattern (same as the lecture "echo" example):
//   socket.emit("event_name", data)          -> send to the server
//   socket.on("event_name", function(data))  -> receive from the server

const socket = io();   // connects to the same server the page came from

// Rematch sends the group back here with ?room=CODE so they land in the same lobby.
const roomFromUrl = new URLSearchParams(window.location.search).get("room");
if (roomFromUrl) {
    socket.emit("join_room", { code: roomFromUrl });
}

// A Wi-Fi blip drops the socket, and Socket.IO reconnects on its own. The server
// holds your seat for a few seconds, so ask for it back as soon as we're connected.
let rejoining = false;
socket.on("connect", () => {
    if (!currentRoom) return;
    rejoining = true;
    socket.emit("join_room", { code: currentRoom.code });
});

const noRoomSection = document.getElementById("no-room");
const inRoomSection = document.getElementById("in-room");
const codeInput = document.getElementById("code-input");
const errorText = document.getElementById("lobby-error");
const roundsInput = document.getElementById("rounds");
const maxPlayersInput = document.getElementById("max-players");

// ----- Sending -----
document.getElementById("create-btn").addEventListener("click", () => {
    socket.emit("create_room");
});

document.getElementById("join-btn").addEventListener("click", () => {
    socket.emit("join_room", { code: codeInput.value });
});

document.getElementById("start-btn").addEventListener("click", () => {
    socket.emit("start_game");
});

document.getElementById("leave-btn").addEventListener("click", () => {
    socket.emit("leave_room");
    history.replaceState(null, "", window.location.pathname);
    currentRoom = null;   // so a reconnect doesn't rejoin, and closing the tab doesn't "abandon"
    showNoRoom();
});

const ANIMALS_INFO = {
    hamster: {
        emoji: "🐹",
        ability: "Cheek Pouch",
        how: "Opens your cheeks for a few seconds. Snacks you catch are stored (up to 3), then scored with a bonus point each. You move slower while they're stored.",
    },
    cat: {
        emoji: "🐱",
        ability: "Pounce",
        how: "Dashes the way you're facing, with a wider mouth. You can't move for a moment after you land, and a chubbier cat doesn't jump as far.",
    },
    dog: {
        emoji: "🐶",
        ability: "Bark",
        how: "Slows nearby animals and tugs falling snacks toward you. You pause briefly after the bark.",
    },
};

document.getElementById("confirm-character-btn").addEventListener("click", () => {
    const mine = myPlayer();
    if (!mine) return;
    socket.emit("select_character", { animal: mine.animal, color: mine.color, confirm: true });
});

document.getElementById("change-character-btn").addEventListener("click", () => {
    const mine = myPlayer();
    if (!mine) return;
    socket.emit("select_character", { animal: mine.animal, color: mine.color, confirm: false });
});

// ----- Receiving -----
socket.on("room_update", (room) => {
    // room = {code, host_id, players: [{id, username, animal, color, confirmed}], settings}
    errorText.textContent = "";
    rejoining = false;
    currentRoom = room;
    noRoomSection.classList.add("hidden");
    inRoomSection.classList.remove("hidden");

    document.getElementById("room-code").textContent = room.code;
    if (new URLSearchParams(window.location.search).get("room")) {
        history.replaceState(null, "", window.location.pathname);
    }
    renderPlayers(room);
    renderCharacterPicker(room);

    currentSettings = room.settings;
    const botCount = room.settings.bots || 0;
    const botText = botCount === 0
        ? "no bots"
        : botCount + " " + room.settings.bot_difficulty + " bot" + (botCount === 1 ? "" : "s");
    document.getElementById("settings-text").textContent =
        room.settings.rounds + " rounds · up to " + room.settings.max_players + " players · " +
        room.settings.round_seconds + "s rounds · " +
        room.settings.countdown_seconds + "s countdown · " +
        room.settings.break_seconds + "s break · " +
        room.settings.faint_seconds + "s faint · " +
        botText;

    const amHost = room.host_id === MY_USER_ID;
    // Bots are always confirmed. Only humans have to lock in a character.
    const humans = room.players.filter((player) => !player.is_bot);
    const allReady = humans.length > 0 && humans.every((player) => player.confirmed);
    document.getElementById("start-btn").classList.toggle("hidden", !amHost);
    document.getElementById("start-btn").disabled = !allReady;
    document.getElementById("ready-hint").classList.toggle("hidden", !amHost || allReady);
    document.getElementById("waiting-text").classList.toggle("hidden", amHost);
    document.getElementById("host-settings").classList.toggle("hidden", !amHost);
    if (amHost) fillTimeSettings(room.settings);
});

["rounds", "max-players", "round-seconds", "countdown-seconds", "break-seconds", "faint-seconds", "bots", "bot-difficulty"].forEach((id) => {
    document.getElementById(id).addEventListener("change", sendTimeSettings);
});

socket.on("lobby_error", (data) => {
    errorText.textContent = data.message;
    if (rejoining) {
        // We were away too long and the room closed (or filled up) meanwhile.
        rejoining = false;
        currentRoom = null;
        showNoRoom();
        return;
    }
    if (currentSettings) fillTimeSettings(currentSettings);
});

let leavingForGame = false;

socket.on("game_starting", (data) => {
    leavingForGame = true;
    window.location.href = "/game/" + data.code;
});

// Closed the tab or opened another page without Leave Room.
window.addEventListener("pagehide", (event) => {
    if (event.persisted || leavingForGame || !currentRoom) return;
    socket.emit("abandon");
});

let currentSettings = null;
let currentRoom = null;
let fillingTimeSettings = false;

function myPlayer() {
    if (!currentRoom) return null;
    return currentRoom.players.find((player) => player.id === MY_USER_ID) || null;
}

function comboTaken(animal, color) {
    if (!currentRoom || !animal || !color) return false;
    // A bot will give the combo up if you confirm it, so it isn't "taken".
    return currentRoom.players.some((player) =>
        player.id !== MY_USER_ID && !player.is_bot && player.confirmed &&
        player.animal === animal && player.color === color
    );
}

function renderPlayers(room) {
    const list = document.getElementById("player-list");
    list.innerHTML = "";
    room.players.forEach((player) => {
        const li = document.createElement("li");
        li.className = "player-row";

        if (player.animal && player.color) {
            const img = document.createElement("img");
            img.className = "player-preview";
            img.alt = "";
            img.src = spriteSrc(player.animal, player.color);
            li.appendChild(img);
        } else {
            const mark = document.createElement("span");
            mark.textContent = "🐾";
            li.appendChild(mark);
        }

        const name = document.createElement("span");
        const tag = player.is_bot ? "🤖 " : "";
        const crown = player.id === room.host_id ? " 👑" : "";
        name.textContent = tag + player.username + crown;

        const status = document.createElement("span");
        status.className = "player-status";
        if (!player.is_bot && player.connected === false) {
            status.textContent = "reconnecting…";
        } else if (player.confirmed) {
            status.textContent = player.color + " " + player.animal;
        } else if (player.animal || player.color) {
            status.textContent = "still choosing";
        } else {
            status.textContent = "hasn't picked yet";
        }

        li.append(name, status);
        list.appendChild(li);
    });
}

function renderCharacterPicker(room) {
    const mine = room.players.find((player) => player.id === MY_USER_ID);
    const locked = !!(mine && mine.confirmed);
    const animal = mine ? mine.animal : null;
    const color = mine ? mine.color : null;
    const taken = comboTaken(animal, color);

    const animalPicker = document.getElementById("animal-picker");
    animalPicker.innerHTML = "";
    ANIMALS.forEach((name) => {
        const button = document.createElement("button");
        button.type = "button";
        const info = ANIMALS_INFO[name] || { emoji: "🐾", ability: "Ability", how: "" };
        button.className = "animal-option" + (name === animal ? " selected" : "");
        button.disabled = locked;
        const emoji = document.createElement("span");
        emoji.className = "animal-emoji";
        emoji.textContent = info.emoji;
        const label = document.createElement("span");
        label.className = "animal-name";
        label.textContent = name;
        const ability = document.createElement("span");
        ability.className = "ability-name";
        ability.textContent = info.ability;
        const how = document.createElement("span");
        how.className = "ability-how";
        how.textContent = info.how;
        button.append(emoji, label, ability, how);
        button.addEventListener("click", () => {
            socket.emit("select_character", { animal: name, color: color, confirm: false });
        });
        animalPicker.appendChild(button);
    });

    const colorPicker = document.getElementById("color-picker");
    colorPicker.innerHTML = "";
    Object.keys(COLORS).forEach((name) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "color-swatch" + (name === color ? " selected" : "");
        button.style.background = COLORS[name];
        button.title = name;
        const unavailable = animal && comboTaken(animal, name);
        if (unavailable) button.classList.add("taken");
        button.disabled = locked || unavailable;
        button.addEventListener("click", () => {
            socket.emit("select_character", { animal: animal, color: name, confirm: false });
        });
        colorPicker.appendChild(button);
    });

    const preview = document.getElementById("character-preview");
    const previewImg = document.getElementById("character-preview-img");
    const status = document.getElementById("character-status");
    if (animal && color) {
        preview.classList.remove("hidden");
        previewImg.src = spriteSrc(animal, color);
        previewImg.alt = color + " " + animal;
    } else {
        preview.classList.add("hidden");
        previewImg.removeAttribute("src");
    }

    if (locked) {
        status.textContent = "You're a " + color + " " + animal + ". Change if you want a different one.";
    } else if (animal && color && taken) {
        status.textContent = "That " + color + " " + animal + " is already taken.";
    } else if (animal && color) {
        status.textContent = "This " + color + " " + animal + " is open. Confirm to lock it in.";
    } else {
        status.textContent = "Choose an animal and a color.";
    }

    document.getElementById("confirm-character-btn").classList.toggle("hidden", locked);
    document.getElementById("confirm-character-btn").disabled = locked || !animal || !color || taken;
    document.getElementById("change-character-btn").classList.toggle("hidden", !locked);
}

function spriteSrc(animal, color) {
    return "/static/assets/" + animal + "/" + animal + "_" + color + "_idle.png";
}

function setIfIdle(id, value) {
    const el = document.getElementById(id);
    // A room update arrives when someone else locks a character. Don't wipe
    // a number the host is still typing.
    if (document.activeElement === el) return;
    el.value = value;
}

function fillTimeSettings(settings) {
    fillingTimeSettings = true;
    setIfIdle("rounds", settings.rounds ?? 3);
    setIfIdle("max-players", settings.max_players ?? 4);
    setIfIdle("round-seconds", settings.round_seconds);
    setIfIdle("countdown-seconds", settings.countdown_seconds);
    setIfIdle("break-seconds", settings.break_seconds);
    setIfIdle("faint-seconds", settings.faint_seconds);
    setIfIdle("bots", settings.bots || 0);
    setIfIdle("bot-difficulty", settings.bot_difficulty || "normal");
    fillingTimeSettings = false;
}

function readClamped(id, low, high, fallback) {
    const el = document.getElementById(id);
    let value = Number(el.value);
    if (!Number.isFinite(value)) value = fallback;
    value = Math.min(high, Math.max(low, Math.round(value)));
    el.value = value;
    return value;
}

function sendTimeSettings() {
    if (fillingTimeSettings || !currentSettings) return;
    socket.emit("update_settings", {
        rounds: readClamped("rounds", 1, 5, 3),
        max_players: readClamped("max-players", 2, 4, 4),
        round_seconds: readClamped("round-seconds", 10, 120, 15),
        countdown_seconds: readClamped("countdown-seconds", 1, 20, 3),
        break_seconds: readClamped("break-seconds", 0, 30, 3),
        faint_seconds: readClamped("faint-seconds", 1, 15, 3),
        bots: readClamped("bots", 0, 3, 0),
        bot_difficulty: document.getElementById("bot-difficulty").value,
    });
}

function showNoRoom() {
    inRoomSection.classList.add("hidden");
    noRoomSection.classList.remove("hidden");
}
