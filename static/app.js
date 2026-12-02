(() => {
  const MAX_HISTORY = 10;
  const STORAGE_KEY = "agri-bot-history";

  const messagesEl = document.getElementById("messages");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("message");
  const sendBtn = document.getElementById("send");
  const typing = document.getElementById("typing");

  /** @type {{role: string, content: string}[]} */
  let history = loadHistory();

  function loadHistory() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(-MAX_HISTORY) : [];
    } catch {
      return [];
    }
  }

  function saveHistory() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(history.slice(-MAX_HISTORY)));
    } catch {
      /* ignore quota */
    }
  }

  function addBubble(role, text, extraClass) {
    const el = document.createElement("div");
    el.className = `bubble ${role}${extraClass ? " " + extraClass : ""}`;
    el.textContent = text;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return el;
  }

  function renderHistory() {
    messagesEl.innerHTML = "";
    if (!history.length) {
      addBubble(
        "bot",
        "Namaste. Ask me about crops, soil, watering, pests, fertilizer, or harvesting.",
        "welcome"
      );
      return;
    }
    for (const turn of history) {
      addBubble(turn.role === "user" ? "user" : "bot", turn.content);
    }
  }

  function setBusy(busy) {
    sendBtn.disabled = busy;
    input.disabled = busy;
    typing.hidden = !busy;
  }

  function resizeInput() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
  }

  input.addEventListener("input", resizeInput);

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = (input.value || "").trim();
    if (!message) return;
    if (message.length > 1000) {
      addBubble("bot", "Please keep your question under 1000 characters.", "error");
      return;
    }

    addBubble("user", message);
    const prior = history.slice(-MAX_HISTORY);
    history.push({ role: "user", content: message });
    saveHistory();
    input.value = "";
    resizeInput();
    setBusy(true);

    try {
      const res = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history: prior }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch {
        data = {};
      }

      if (!res.ok) {
        const err =
          data.error ||
          (res.status === 429
            ? "Too many questions. Please wait a minute."
            : "Could not get an answer. Please try again.");
        addBubble("bot", err, "error");
        history.pop();
        saveHistory();
        return;
      }

      const reply = (data.reply || "").trim() || "No answer returned.";
      addBubble("bot", reply);
      history.push({ role: "assistant", content: reply });
      history = history.slice(-MAX_HISTORY);
      saveHistory();
    } catch {
      addBubble(
        "bot",
        "Network problem. Check your connection and try again.",
        "error"
      );
      history.pop();
      saveHistory();
    } finally {
      setBusy(false);
      input.focus();
    }
  });

  renderHistory();
  input.focus();
})();
