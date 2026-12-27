const log = document.getElementById("log");
const welcome = document.getElementById("welcome");
const form = document.getElementById("form");
const box = document.getElementById("message");
const send = document.getElementById("send");
let threadId = null;
let chatNumber = 0;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

// Adds text with **bold** parts. Uses text nodes only, so a reply can never run code.
function addText(parent, text) {
  text.split(/\*\*(.+?)\*\*/g).forEach((part, i) => {
    if (part) parent.append(i % 2 ? element("strong", "", part) : part);
  });
}

function showVerdict(parent, text) {
  const match = text.match(/^\s*\**\s*verdict\s*:?\s*\**\s*:?\s*(scam|be careful|suspicious|looks safe|safe)\b[.*]*/i);
  if (!match) return text;
  const word = match[1].toLowerCase();
  const kind = word === "scam" ? "scam" : word.includes("safe") ? "safe" : "careful";
  parent.append(element("div", "verdict " + kind, match[1]));
  return text.slice(match[0].length);
}

function showReply(parent, text) {
  text = showVerdict(parent, text);
  // Granite sometimes puts every heading of a message check on one line.
  text = text.replace(/[ \t]*(\*\*(?:Why|Do this now|Remember):?\*\*)/g, "\n$1");
  let list = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    const item = line.match(/^(?:([-*•])|(\d+)[.)])\s+(.*)/);
    if (item) {
      const tag = item[1] ? "ul" : "ol";
      if (!list || list.localName !== tag) {
        list = element(tag);
        if (item[2]) list.start = Number(item[2]);
        parent.append(list);
      }
      const entry = element("li");
      addText(entry, item[3]);
      list.append(entry);
    } else {
      list = null;
      const paragraph = element("p");
      addText(paragraph, line.replace(/^#+\s*(.*)/, "**$1**"));
      parent.append(paragraph);
    }
  }
}

async function ask(message) {
  const chat = chatNumber;
  welcome.hidden = true;
  const mine = element("div", "mine");
  mine.append(element("p", "", message));
  const reply = element("div", "reply");
  reply.append(element("p", "waiting", "PaisaSaathi is writing…"));
  log.append(mine, reply);
  mine.scrollIntoView({ block: "start" });
  send.disabled = true;

  let data;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, thread_id: threadId }),
    });
    data = await response.json();
  } catch {
    data = { error: "The local server is not running. Start it again and retry." };
  }
  if (chat !== chatNumber) return;

  send.disabled = false;
  reply.replaceChildren();
  if (data.error) {
    reply.append(element("p", "error", data.error));
  } else {
    threadId = data.thread_id;
    showReply(reply, data.reply);
    if (data.hidden) {
      reply.append(element("p", "hidden-note", "A private number in your message was hidden before it was sent."));
    }
  }
  mine.scrollIntoView({ block: "start" });
  box.focus();
}

function resize() {
  box.style.height = "auto";
  box.style.height = box.scrollHeight + 2 + "px";
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = box.value.trim();
  if (!message || send.disabled) return;
  box.value = "";
  resize();
  ask(message);
});

box.addEventListener("input", resize);
box.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

welcome.addEventListener("click", (event) => {
  if (event.target.localName === "button") ask(event.target.textContent);
});

document.getElementById("new-chat").addEventListener("click", () => {
  chatNumber += 1;
  threadId = null;
  send.disabled = false;
  log.replaceChildren(welcome);
  welcome.hidden = false;
  box.focus();
});
