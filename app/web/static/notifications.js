// Только живые сообщения. Страницы и формы рендерит FastAPI.
const panel = document.getElementById("alerts");
const statusLine = document.getElementById("connection");
const list = document.getElementById("messages");
const count = document.getElementById("count");
const key = "wiki-alerts-" + panel.dataset.user;
const inbox = JSON.parse(sessionStorage.getItem(key) || "[]");

function render() {
    list.replaceChildren();
    for (const note of inbox) {
        const link = document.createElement("a");
        link.href = "/wiki/articles/" + Number(note.article_id);
        link.textContent = note.message;
        list.append(link);
    }
    if (!inbox.length) list.textContent = "Новых сообщений нет";
    const unread = inbox.filter(note => !note.read).length;
    count.hidden = !unread;
    count.textContent = unread;
    sessionStorage.setItem(key, JSON.stringify(inbox));
}
render();
panel.ontoggle = () => {
    if (panel.open) {
        inbox.forEach(note => note.read = true);
        render();
    }
};
let socket, retry;
function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws/" + panel.dataset.user);
    socket.onopen = () => statusLine.textContent = "На связи";
    socket.onmessage = event => {
        const note = JSON.parse(event.data);
        inbox.unshift({message: note.message, article_id: note.article_id, read: panel.open});
        inbox.splice(20);
        render();
    };
    socket.onclose = () => {
        statusLine.textContent = "Повторное подключение…";
        retry = setTimeout(connect, 3000);
    };
}
window.addEventListener("pageshow", connect);
window.addEventListener("pagehide", () => {
    clearTimeout(retry);
    if (socket) {
        socket.onclose = null;
        socket.close();
    }
});
