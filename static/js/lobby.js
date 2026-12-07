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

    document.getElementById("settings-text").textContent =
        room.settings.rounds + " rounds · up to " + room.settings.max_players + " players";

    const amHost = room.host_id === MY_USER_ID;
    document.getElementById("start-btn").classList.toggle("hidden", !amHost);
    document.getElementById("waiting-text").classList.toggle("hidden", amHost);
});

socket.on("lobby_error", (data) => {
    errorText.textContent = data.message;
});

socket.on("game_starting", (data) => {
    window.location.href = "/game/" + data.code;
});

function showNoRoom() {
    inRoomSection.classList.add("hidden");
    noRoomSection.classList.remove("hidden");
}
