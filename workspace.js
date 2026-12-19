"use strict";
const $ = (id) => document.getElementById(id);
function el(tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}
const icons = {
  plus: "M5 12h14M12 5v14",
  upload: "M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6",
  save: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  arrow: "M12 20V4M5 11l7-7 7 7",
  panel: "M3 4h18v16H3zM9 4v16",
  disk: "M4 3h13l4 4v14H4zM8 21v-8h9v8M8 3v5h7V3",
  moon: "M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z",
  lines: "M3 5h18M3 12h14M3 19h9",
  split: "M2 5h8v14H2zM14 5h8v14h-8z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
};
for (const icon of document.querySelectorAll("[data-icon]")) {
  const path = icons[icon.dataset.icon];
  icon.innerHTML =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
    path +
    '"/></svg>';
}
let docs = [],
  selected = new Set(),
  busy = false,
  chat = null,
  turns = [];

const mobile = () => matchMedia("(max-width:760px)").matches;
const statusText = (s) => ($("status").textContent = s);
const searchHint =
  "Search the selected files. Answers quote passages directly, without a language model.";
function showSide() {
  document.body.classList.remove("collapsed");
  if (mobile()) $("side").classList.add("open");
}
$("toggle").onclick = () =>
  mobile()
    ? $("side").classList.toggle("open")
    : document.body.classList.toggle("collapsed");
$("closeSide").onclick = () => $("side").classList.remove("open");
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $("side").classList.remove("open");
});
$("theme").onclick = () => document.body.classList.toggle("dark");

function wait(value, s) {
  busy = value;
  statusText(s);
  for (const b of document.querySelectorAll("button,input,select")) {
    if (!["toggle", "theme", "closeSide"].includes(b.id)) b.disabled = value;
  }
}
function render() {
  $("scope").textContent = selected.size + " selected";
  $("count").textContent = "Sources · " + docs.length;
  $("files").replaceChildren();
  $("all").textContent =
    selected.size === docs.length && docs.length ? "Clear" : "Select all";
  $("intro").textContent = docs.length
    ? "Ask a question or choose a task. Answers quote your sources directly."
    : "Get answers with citations, compare files and read key excerpts. Files stay in this tab. No AI service is connected.";
  $("example").hidden = !!docs.length;
  $("primary").hidden = $("formats").hidden = !!docs.length;
  if (!docs.length) $("files").append(el("small", "No documents yet"));
  for (const d of docs) {
    const l = el("label"),
      c = el("input"),
      s = el("span", d.name),
      x = el("button", "×");
    c.type = "checkbox";
    c.checked = selected.has(d.name);
    c.onchange = () => {
      c.checked ? selected.add(d.name) : selected.delete(d.name);
      render();
    };
    s.append(
      el(
        "small",
        d.count +
          (d.count === 1 ? " passage" : " passages") +
          " · " +
          (d.hybrid ? "Hybrid" : "Keyword"),
      ),
    );
    x.title = "Remove " + d.name;
    x.onclick = async (e) => {
      e.preventDefault();
      if (
        !confirm(
          "Remove " +
            d.name +
            " from the local index? Excerpts in saved chats remain until you delete those chats.",
        )
      )
        return;
      wait(true, "Removing…");
      try {
        docs = await api("remove", { name: d.name });
        selected.delete(d.name);
        render();
        wait(false, "Source removed. Saved chats keep their excerpts.");
      } catch (err) {
        wait(false, err.message);
      }
    };
    l.append(c, s, x);
    $("files").append(l);
  }
}
async function add(files) {
  if (busy || !files.length) return;
  $("notice").textContent = "";
  showSide();
  for (const [i, f] of files.entries()) {
    const msg = "Indexing " + (i + 1) + " of " + files.length + " · " + f.name;
    $("uploadState").textContent = msg;
    wait(true, msg);
    try {
      if (f.size > 10485760) throw Error("File exceeds 10 MB");
      docs = await api("upload", {}, f);
      selected.add(f.name);
      render();
    } catch (e) {
      $("notice").textContent += f.name + " — " + e.message + "\n";
    }
  }
  $("uploadState").textContent = "";
  wait(false, "Indexed in this tab. Reload to clear.");
  if (!$("notice").textContent) $("side").classList.remove("open");
}
$("primary").onclick = $("drop").onclick = () => $("pick").click();
$("pick").onchange = (e) => {
  add([...e.target.files]);
  e.target.value = "";
};
document.ondragover = (e) => {
  e.preventDefault();
  $("drop").classList.add("over");
};
document.ondrop = (e) => {
  e.preventDefault();
  $("drop").classList.remove("over");
  add([...e.dataTransfer.files]);
};
document.ondragleave = () => $("drop").classList.remove("over");
$("all").onclick = () => {
  selected = new Set(
    selected.size === docs.length ? [] : docs.map((d) => d.name),
  );
  render();
};

const starters = {
  summary: "What are the main points?",
  compare: "What are the key differences and similarities?",
};
function preset(m) {
  $("mode").value = m;
  statusText(
    m === "search"
      ? searchHint
      : "Browser demo · Answers and summaries use source excerpts.",
  );
  $("q").placeholder = "Ask a question about your sources…";
  if (!$("q").value.trim() || Object.values(starters).includes($("q").value))
    $("q").value = starters[m] || "";
  $("q").focus();
}
document.querySelectorAll("[data-mode]").forEach(
  (b) =>
    (b.onclick = () => {
      preset(b.dataset.mode);
      if (selected.size && ["summary", "compare"].includes(b.dataset.mode))
        ask();
    }),
);
$("mode").onchange = (e) => preset(e.target.value);

function highlighted(text, q, answer) {
  const p = el("p");
  const skip = new Set(
    "this that with from they have were what their will then where does when about which how the and can are for".split(
      " ",
    ),
  );
  const words = (s) => s.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  const tokens = new Set(
    [...words(q), ...words(answer.replace(/\[\d+\]/g, ""))].filter(
      (w) => !skip.has(w) && (w.length >= 3 || /\d/.test(w)),
    ),
  );
  for (const part of text.split(/([\p{L}\p{N}]+)/gu)) {
    p.append(tokens.has(part.toLowerCase()) ? el("mark", part) : part);
  }
  return p;
}
function turn(v) {
  const { q, mode, hits, answer } = v;
  $("welcome").hidden = true;
  const box = el("article", "", "turn"),
    a = el("p", "", "answer");
  box.append(el("p", q, "question"), el("b", "LocalMind"), a);
  if (mode === "search") {
    const retry = el("button", "Ask about this instead");
    retry.onclick = () => {
      if (busy) return;
      preset("ask");
      if (!$("q").value.trim()) $("q").value = q;
      statusText("Review your selected sources and question, then press Send.");
    };
    box.append(retry);
  }

  if (v.warning) box.append(el("small", v.warning));
  if (v.citation_note) box.append(el("small", v.citation_note));
  if (mode === "summary")
    box.append(
      el("small", "Summary based on " + hits.length + " sampled passages."),
    );
  const details = hits.map(([label, text], i) => {
    const d = el("details");
    d.open = mode === "search";
    d.append(
      el("summary", "[" + (i + 1) + "] " + label),
      highlighted(text, q, answer),
    );
    return d;
  });
  for (const part of answer.split(/(\[\d+\])/)) {
    const d = details[Number(part.slice(1, -1)) - 1];
    if (/^\[\d+\]$/.test(part) && d) {
      const b = el("button", part, "cite");
      b.title = "Show source passage";
      b.onclick = () => {
        details.forEach((x) => x.classList.remove("focused"));
        d.open = true;
        d.classList.add("focused");
        d.scrollIntoView({ block: "nearest" });
      };
      a.append(b);
    } else a.append(part);
  }
  if (details.length)
    box.append(el("small", "Source passages · Highlights show matching words"));
  if (mode === "compare" && details.length) {
    const pair = el("div", "", "pair"),
      cols = new Map();
    hits.forEach(([label], i) => {
      const name = label.split(" / ")[0];
      if (!cols.has(name)) {
        const col = el("section");
        col.append(el("b", name));
        cols.set(name, col);
        pair.append(col);
        details[i].open = true;
      }
      cols.get(name).append(details[i]);
    });
    box.append(pair);
  } else {
    if (details.length && !a.querySelector(".cite")) details[0].open = true;
    box.append(...details);
  }
  $("thread").append(box);
  return box;
}
function reset() {
  document.querySelectorAll(".turn").forEach((t) => t.remove());
  $("welcome").hidden = false;
  turns = [];
  chat = null;
  $("q").value = "";
  $("mode").value = "ask";
  $("q").placeholder = "Ask a question about your sources…";
  $("side").classList.remove("open");
  document
    .querySelectorAll(".recent")
    .forEach((x) => x.classList.remove("active"));
  statusText("New chat · Your previous conversations are saved locally.");
}
$("clear").onclick = reset;
async function chats() {
  const list = await api("chats");
  $("chats").replaceChildren();
  if (!list.length)
    $("chats").append(el("small", "Your conversations will appear here."));
  for (const item of list) {
    const row = el("div", "", "recent" + (chat === item.id ? " active" : ""));
    const open = el("button", item.title),
      forget = el("button", "×");
    open.title =
      item.title + " · " + new Date(item.updated * 1000).toLocaleString();
    open.onclick = async () => {
      wait(true, "Opening chat…");
      try {
        const data = await api("history", { chat: item.id });
        if (!data.length) throw Error("This chat was removed.");
        reset();
        chat = item.id;
        row.classList.add("active");
        turns = data;
        selected = new Set(
          data.at(-1).names.filter((n) => docs.some((d) => d.name === n)),
        );
        render();
        let last;
        for (const v of data) last = turn(v);
        last.scrollIntoView({ block: "start" });
        wait(
          false,
          "Restored saved chat. Select available sources to continue.",
        );
      } catch (e) {
        wait(false, e.message);
      }
    };
    forget.title = "Delete chat";
    forget.onclick = async () => {
      if (!confirm("Delete this saved conversation and its excerpts?")) return;
      wait(true, "Deleting…");
      try {
        await api("forget", { chat: item.id });
        if (chat === item.id) reset();
        await chats();
        wait(false, "Conversation deleted.");
      } catch (e) {
        wait(false, e.message);
      }
    };
    row.append(open, forget);
    $("chats").append(row);
  }
}
async function ask() {
  const q = $("q").value.trim(),
    mode = $("mode").value;
  if (busy) return;
  if (!selected.size) {
    showSide();
    statusText("Add or select sources first.");
    if (!docs.length) $("pick").click();
    return;
  }
  if (!q) {
    $("q").focus();
    return;
  }
  if (q.length > 1500) {
    statusText("Shorten your question to 1,500 characters or fewer.");
    return;
  }
  wait(true, "Finding relevant passages…");
  const pending = el("article", "", "pending"),
    live = el("p", "Searching…", "answer");
  pending.append(el("p", q, "question"), el("b", "LocalMind"), live);
  $("welcome").hidden = true;
  $("thread").append(pending);
  pending.scrollIntoView({ block: "start" });
  try {
    const result = respond(q, mode, [...selected], turns);
    if (!chat) chat = String(++sequence);
    pending.remove();
    turns.push(result);
    sessions.set(chat, {
      title: turns[0].q,
      updated: Date.now() / 1000,
      id: chat,
      items: turns,
    });
    turn(result).scrollIntoView({ block: "start" });
    $("q").value = "";
    await chats();
    wait(
      false,
      mode === "search"
        ? searchHint
        : "Extractive answers · Click a citation to inspect its source.",
    );
  } catch (e) {
    pending.remove();
    $("welcome").hidden = !!turns.length;
    wait(false, e.message);
  }
}
$("send").onclick = ask;
$("q").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    ask();
  }
};
$("save").onclick = () => {
  if (!turns.length) {
    statusText("Ask a question before exporting.");
    return;
  }
  const history = turns.map((v) =>
    [
      v.q,
      v.answer,
      ...v.hits.map(([n, b], i) => "[" + (i + 1) + "] " + n + "\n" + b),
    ].join("\n\n"),
  );
  const a = el("a");
  a.download = "LocalMind.txt";
  a.href = URL.createObjectURL(
    new Blob([history.join("\n\n———\n\n")], { type: "text/plain" }),
  );
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
};
async function init() {
  wait(true, "Opening your local library…");
  try {
    docs = await api("library");
    selected = new Set(docs.map((d) => d.name));
    render();
    await chats();
    wait(false, "Extractive demo · Files and chats clear when you reload.");
  } catch (e) {
    wait(false, "Could not load the demo. Please reload.");
  }
}
init();

$("example").onclick = async () => {
  await add([
    new File(
      [
        "Harbor Library members may borrow books for 21 days. Each book may be renewed once.\n\nThe reading room opens at 9 am on weekdays.",
      ],
      "Harbor Library.txt",
    ),
    new File(
      [
        "Hill Library members may borrow books for 14 days. Each book may be renewed twice.\n\nThe reading room opens at 10 am on weekdays.",
      ],
      "Hill Library.txt",
    ),
  ]);
  $("mode").value = "compare";
  $("q").value = "How long can members borrow books?";
  await ask();
};
