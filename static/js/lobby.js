// lobby.js (owner: Teammate B)
// Talks to the server with Socket.IO. The basic events already work;
// Teammate B: add the host settings controls and make it look nice.
//
// Pattern (same as the lecture "echo" example):
//   socket.emit("event_name", data)          -> send to the server
//   socket.on("event_name", function(data))  -> receive from the server

const socket = io();   // connects to the same server the page came from

const noRoomSection = document.getElementById("no-room");
const inRoomSection = document.getElementById("in-room");
const codeInput = document.getElementById("code-input");
const errorText = document.getElementById("lobby-error");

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
    showNoRoom();
});

// ----- Receiving -----
socket.on("room_update", (room) => {
    // room = {code, host_id, players: [{id, username, hamster_color}], settings}
    errorText.textContent = "";
    noRoomSection.classList.add("hidden");
    inRoomSection.classList.remove("hidden");

    document.getElementById("room-code").textContent = room.code;

    const list = document.getElementById("player-list");
    list.innerHTML = "";
    room.players.forEach((player) => {
        const li = document.createElement("li");
        // textContent (not innerHTML) so usernames can't inject HTML
        li.textContent = "🐹 " + player.username + (player.id === room.host_id ? " 👑" : "");
        list.appendChild(li);
    });

    currentSettings = room.settings;
    document.getElementById("settings-text").textContent =
        room.settings.rounds + " rounds · up to " + room.settings.max_players + " players · " +
        room.settings.round_seconds + "s rounds · " +
        room.settings.countdown_seconds + "s countdown · " +
        room.settings.break_seconds + "s break · " +
        room.settings.faint_seconds + "s faint";

    const amHost = room.host_id === MY_USER_ID;
    document.getElementById("start-btn").classList.toggle("hidden", !amHost);
    document.getElementById("waiting-text").classList.toggle("hidden", amHost);
    document.getElementById("host-settings").classList.toggle("hidden", !amHost);
    if (amHost) fillTimeSettings(room.settings);
});

["round-seconds", "countdown-seconds", "break-seconds", "faint-seconds"].forEach((id) => {
    document.getElementById(id).addEventListener("change", sendTimeSettings);
});

socket.on("lobby_error", (data) => {
    errorText.textContent = data.message;
    if (currentSettings) fillTimeSettings(currentSettings);
});

socket.on("game_starting", (data) => {
    window.location.href = "/game/" + data.code;
});

let currentSettings = null;
let fillingTimeSettings = false;

function fillTimeSettings(settings) {
    fillingTimeSettings = true;
    document.getElementById("round-seconds").value = settings.round_seconds;
    document.getElementById("countdown-seconds").value = settings.countdown_seconds;
    document.getElementById("break-seconds").value = settings.break_seconds;
    document.getElementById("faint-seconds").value = settings.faint_seconds;
    fillingTimeSettings = false;
}

function sendTimeSettings() {
    if (fillingTimeSettings || !currentSettings) return;
    socket.emit("update_settings", {
        rounds: currentSettings.rounds,
        max_players: currentSettings.max_players,
        round_seconds: Number(document.getElementById("round-seconds").value),
        countdown_seconds: Number(document.getElementById("countdown-seconds").value),
        break_seconds: Number(document.getElementById("break-seconds").value),
        faint_seconds: Number(document.getElementById("faint-seconds").value),
    });
}

function showNoRoom() {
    inRoomSection.classList.add("hidden");
    noRoomSection.classList.remove("hidden");
}
