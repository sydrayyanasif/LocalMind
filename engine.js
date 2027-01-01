"use strict";
// No uploads or durable storage. The library belongs to this page instance.
const library = new Map(),
  sessions = new Map();
let sequence = 0, uploadSequence = 0;
const stop = new Set(
  "what is are it this thia in these those how have can the an for a of about who where do did does has and or to why when from on file document pdf documents my please tell me i contents show explain".split(
    " ",
  ),
);
function terms(text) {
  return (text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [])
    .filter((w) => !stop.has(w))
    .map((w) => (w.length > 4 ? w.replace(/s$/, "") : w));
}
function passage(label, text) {
  const tokens = terms(text),
    freq = new Map();
  for (const t of tokens) freq.set(t, (freq.get(t) || 0) + 1);
  return { label, text, freq, length: tokens.length };
}
function rank(rows, q) {
  const words = [...new Set(terms(q))].slice(0, 60);
  const mean = rows.reduce((n, r) => n + r.length, 0) / rows.length || 1;
  const weights = words.map((t) =>
    Math.log(
      (rows.length + 1) / (rows.filter((r) => r.freq.has(t)).length + 0.5),
    ),
  );
  return rows
    .map((r) => {
      let score = 0;
      words.forEach((t, i) => {
        const f = r.freq.get(t) || 0;
        score +=
          (weights[i] * f * 2.2) /
          (f + 1.2 * (0.25 + (0.75 * r.length) / mean));
      });
      return { r, score };
    })
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .map((x) => x.r);
}
function respond(q, mode, names, history) {
  if (mode === "compare" && names.length !== 2)
    throw Error("Select exactly two files for comparison.");
  if (mode === "summary" && names.length > 6)
    throw Error("Select up to six documents for a summary.");
  const versions = names.map(name => library.get(name).uploadId);
  const result = { q, mode, names, versions, hits: [], answer: "" };
  if (/^(hi|hello|hey)[.!\s]*$/i.test(q)) {
    result.answer =
      "Hi! Ask about a topic in your files or select Summarize for an overview.";
    return result;
  }
  const groups = names.map((n) => library.get(n)),
    rows = groups.flat();
  const last = history.at(-1);
  let query = q;
  if (
    mode === "ask" &&
    last?.mode === "ask" &&
    last.versions?.length === versions.length &&
    versions.every((id, i) => last.versions[i] === id) &&
    /\b(that|they|it|more|also|their)\b/i.test(q)
  )
    query += " " + last.q;
  const broad =
    !terms(query).length ||
    /\b(overview|summary|summari[sz]e|main points|key points|what.s in this)\b/i.test(
      query,
    );
  const sample = [];
  for (let i = 0; i < 6; i++)
    for (const g of groups) if (g[i] && sample.length < 6) sample.push(g[i]);
  let hits = rank(rows, query).slice(0, 5);
  if (mode === "summary" || broad) hits = sample;
  if (mode === "compare")
    hits = groups.flatMap((g) => {
      const top = rank(g, query);
      return (top.length ? top : g).slice(0, 2);
    });
  if (!hits.length) {
    result.answer =
      "No matching passage. Try words from the document or choose Summarize.";
    return result;
  }
  result.hits = hits.map((r) => [r.label, r.text]);
  if (mode === "search") result.answer = "Matching passages";
  else if (mode === "compare")
    result.answer =
      "Compare the original excerpts below. Where no terms match, the first passages are shown.";
  else
    result.answer = hits
      .slice(0, broad || mode === "summary" ? 6 : 3)
      .map((hit, i) => {
        const sentences = hit.text
          .split(/(?<=[.!?])\s+/)
          .map((s) => passage("", s));
        const best =
          broad || mode === "summary"
            ? sentences[0]
            : rank(sentences, query)[0] || sentences[0];
        return best.text + " [" + (i + 1) + "]";
      })
      .join("\n\n");
  return result;
}
async function api(path, data = {}, file) {
  if (path === "history") return sessions.get(data.chat)?.items || [];
  if (path === "chats")
    return [...sessions.values()].sort((a, b) => b.updated - a.updated);
  if (path === "forget") return sessions.delete(data.chat);
  if (path === "remove") library.delete(data.name);
  if (path === "upload") {
    if (library.has(file.name))
      throw Error("Remove the existing file first or use another name.");
    if (library.size >= 12) throw Error("Limit of 12 files per tab.");
    const rows = await readDocument(file);
    if (!rows.length)
      throw Error("No text found. Scanned files need OCR first.");
    Object.defineProperty(rows, "uploadId", {value: ++uploadSequence});
    library.set(file.name, rows);
  }
  return [...library].map(([name, rows]) => ({
    name,
    count: rows.length,
    hybrid: false,
  }));
}
async function readDocument(file) {
  const ext = file.name.toLowerCase().split(".").pop(),
    rows = [];
  let length = 0;
  function addText(label, raw) {
    const text = raw.replace(/\s+/g, " ").trim();
    if (!text) return;
    length += text.length;
    if (length > 750000 || rows.length >= 3000)
      throw Error("Too much text. Try a smaller excerpt.");
    for (const s of text.match(/.{1,650}(?:\s|$)|.{1,650}/gu) || [])
      rows.push(passage(file.name + " / " + label, s.trim()));
  }
  if (["txt", "md"].includes(ext)) {
    const parts = (await file.text()).split(/\n\s*\n/);
    parts.forEach((p, i) => addText("paragraph " + (i + 1), p));
  } else if (ext === "pdf") {
    const pdf = await import("./pdf.mjs");
    pdf.GlobalWorkerOptions.workerSrc = "./pdf.worker.mjs";
    const task = pdf.getDocument({
      data: new Uint8Array(await file.arrayBuffer()),
      isEvalSupported: false,
      useWorkerFetch: false,
      isOffscreenCanvasSupported: false,
    });
    try {
      const doc = await task.promise;
      if (doc.numPages > 150)
        throw Error("The browser demo supports up to 150 pages.");
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i),
          content = await page.getTextContent();
        addText("page " + i, content.items.map((x) => x.str).join(" "));
        page.cleanup();
      }
    } finally {
      await task.destroy();
    }
  } else if (["docx", "pptx", "xlsx"].includes(ext)) {
    await readOffice(file, ext, addText);
  } else throw Error("Choose PDF, DOCX, PPTX, XLSX, TXT or Markdown.");
  return rows;
}
async function readOffice(file, ext, addText) {
  const paths = {
    docx: /^word\/document\.xml$/,
    pptx: /^ppt\/slides\/slide\d+\.xml$/,
    xlsx: /^xl\/(sharedStrings|worksheets\/sheet\d+)\.xml$/,
  };
  let total = 0;
  const entries = fflate.unzipSync(new Uint8Array(await file.arrayBuffer()), {
    filter(meta) {
      if (!paths[ext].test(meta.name)) return false;
      total += meta.originalSize;
      if (total > 12000000) throw Error("Office XML exceeds the demo limit.");
      return true;
    },
  });
  function xml(key) {
    const raw = new TextDecoder().decode(entries[key]);
    if (/<!DOCTYPE|<!ENTITY/i.test(raw))
      throw Error("Unsupported XML declaration.");
    const doc = new DOMParser().parseFromString(raw, "application/xml");
    if (doc.querySelector("parsererror")) throw Error("Invalid document XML.");
    return doc;
  }
  const nodes = (n, k) => Array.from(n.getElementsByTagNameNS("*", k));
  const text = (n) =>
    nodes(n, "t")
      .map((x) => x.textContent)
      .join("");
  const shared = "xl/sharedStrings.xml";
  const strings = entries[shared] ? nodes(xml(shared), "si").map(text) : [];
  for (const key of Object.keys(entries).sort((a, b) =>
    a.localeCompare(b, "en", { numeric: true }),
  )) {
    if (key === shared) continue;
    const doc = xml(key);
    if (ext === "xlsx") {
      let header;
      for (const row of nodes(doc, "row")) {
        const values = {};
        for (const c of nodes(row, "c")) {
          const t = c.getAttribute("t"),
            v = nodes(c, "v")[0]?.textContent || "";
          const value =
            t === "s" ? strings[Number(v)] : t === "inlineStr" ? text(c) : v;
          if (value)
            values[(c.getAttribute("r") || "").replace(/\d/g, "")] = value;
        }
        if (!Object.keys(values).length) continue;
        const line = Object.entries(values)
          .map(([col, v]) => (header ? (header[col] || col) + " " + v : v))
          .join(" · ");
        addText(
          key.split("/").pop().replace(".xml", "") +
            " row " +
            row.getAttribute("r"),
          line,
        );
        header ??= values;
      }
    } else {
      const parts = nodes(doc, "p").map(text);
      if (ext === "pptx")
        addText("slide " + key.match(/\d+/)[0], parts.join(" "));
      else parts.forEach((s, i) => addText("paragraph " + (i + 1), s));
    }
  }
}
