// Tahuti Study front end: plain JS, hash routes, talks to the local API.
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const api = async (url, opt) => { const r = await fetch(url, opt); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText); return r.json(); };
const view = $("#view");
let CARDS = [], SPREADS = [], STATUS = {};
const byId = id => CARDS.find(c => c.id === id);
const VS = "︎";

/* ---------- a card: your picture, or the symbolic placeholder ---------- */
function lum(hex){ const n = parseInt(hex.slice(1), 16); const r = (n>>16&255)/255, g = (n>>8&255)/255, b = (n&255)/255; return .2126*r+.7152*g+.0722*b; }
function face(c){
  if (c.image) return `<img src="/deck/${c.id}.jpg" alt="${esc(c.name)}" loading="lazy">`;
  const ink = lum(c.colour) > .55 ? "#15121c" : "#fbf6e9";
  const top = c.arcana === "major" ? c.number : (/^\d+$/.test(c.number) ? (c.number === "1" ? "ACE" : c.number) : c.number.toUpperCase());
  const mid = c.arcana === "major" ? c.hebrew : (c.glyph || "");
  const low = c.arcana === "major" ? (c.glyph || c.element) : c.number === "1" ? c.element : (c.title || "");
  return `<svg viewBox="0 0 100 160" role="img" aria-label="${esc(c.name)}">
   <defs><linearGradient id="g${c.id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c.colour}" stop-opacity=".85"/><stop offset="1" stop-color="${c.colour}"/></linearGradient></defs>
   <rect width="100" height="160" fill="url(#g${c.id})"/><rect x="6" y="6" width="88" height="148" rx="4" fill="none" stroke="${ink}" stroke-opacity=".6"/>
   <text x="50" y="24" text-anchor="middle" font-size="13" font-weight="700" fill="${ink}" font-family="Inter,sans-serif">${esc(top)}</text>
   <text x="50" y="88" text-anchor="middle" font-size="${c.arcana === "major" ? 46 : 22}" fill="${ink}">${esc(mid)}</text>
   <text x="50" y="114" text-anchor="middle" font-size="11" fill="${ink}" font-family="Inter,sans-serif">${esc(low)}</text>
   <rect x="7" y="128" width="86" height="25" fill="#0003"/>
   <text x="50" y="145" text-anchor="middle" font-size="${c.name.replace(/^The /, "").length > 15 ? 7.2 : 9.5}" font-weight="700" fill="${ink}" font-family="Inter,sans-serif">${esc(c.name.replace(/^The /, "").toUpperCase())}</text></svg>`;
}
const cardEl = (c, extra = "") => `<a class="tcard ${extra}" href="#/cards/${c.id}" title="${esc(c.name)}">${face(c)}</a>`;
const backEl = () => STATUS.deck_back ? `<span class="tcard back"><img src="/deck/back.jpg" alt="Card back"></span>` : `<span class="tcard back"></span>`;

/* ---------- routes ---------- */
const routes = { today, reading, cards, library, read, al, journal };
async function route(){
  const [name = "today", ...args] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  document.querySelectorAll("nav a").forEach(a => a.toggleAttribute("aria-current", a.getAttribute("href") === `#/${name === "read" ? "library" : name}`));
  try { await (routes[name] || today)(...args); } catch (e) { view.innerHTML = `<div class="panel">Something went wrong: ${esc(e.message)}</div>`; }
  view.focus({ preventScroll: true });
}

async function today(){
  const [t, sky] = await Promise.all([api("/api/today"), api("/api/chart")]);
  view.innerHTML = `<div class="today">
   <section><h1>Today</h1><p class="verse" style="font-size:22px;color:var(--gold);margin:0">${esc(t.short)}</p>
    <p class="muted">${esc(t.long)}</p>
    <h2 style="margin-top:22px">The day's cards</h2>
    <div class="daycards">${t.cards.map(x => `<figure>${cardEl(x.card)}<figcaption><b>${esc(x.card.name)}</b><span class="muted small">${esc(x.why)}: ${esc(x.what)}</span></figcaption></figure>`).join("")}</div>
    <p class="muted small">The Atu of the day's planet, of the Sun's and Moon's signs, and the small card of the Sun's decan (Liber 777).</p>
    <h2 style="margin-top:22px">The sky now</h2>
    <table class="books"><tr><th>Planet</th><th>Position</th><th>Cards</th></tr>${sky.points.map(p => `<tr><td>${p.glyph}\uFE0E ${esc(p.name)}</td><td>${esc(p.text)}</td><td>${p.cards.map(x => `<a href="#/cards/${x.card.id}" title="${esc(x.why)}">${esc(x.card.name)}</a>`).join(" · ")}</td></tr>`).join("")}</table>
    <p class="muted small">${sky.aspects.slice(0, 8).map(a => `${esc(a.a)} ${a.glyph} ${esc(a.b)}`).join(" · ")}</p></section>
   <section>${STATUS.thelemic_day ? `<iframe class="dayframe" src="/day/" title="Thelemic Day"></iframe>` : `<div class="panel">Thelemic Day wasn't downloaded when this image was built. Rebuild with internet access to include it.</div>`}</section></div>`;
}

let current = null, selected = -1;
async function reading(){
  view.innerHTML = `<div class="row" style="margin-bottom:12px">
    <select id="spread">${SPREADS.map(s => `<option value="${s.key}">${esc(s.name)}</option>`).join("")}</select>
    <input id="q" class="grow" placeholder="Your question (optional)">
    <button id="draw">Shuffle and draw</button><button id="reveal" class="ghost" disabled>Reveal next</button>
    <button id="save" class="ghost" disabled>Save to journal</button></div>
   <p class="muted" id="about"></p>
   <div class="reading"><div class="table" id="table"></div><aside class="panel" id="side"><p class="muted">Think of your question, then press <b>Shuffle and draw</b>. Click a card to read about it.</p></aside></div>`;
  const sel = $("#spread"); sel.value = localStorage.getItem("spread") || "three";
  const lay = () => layout(SPREADS.find(s => s.key === sel.value));
  sel.onchange = () => { localStorage.setItem("spread", sel.value); current = null; lay(); };
  $("#draw").onclick = async () => { current = await api(`/api/draw?spread=${sel.value}`); current.revealed = 0; current.question = $("#q").value; selected = -1; lay(); revealNext(); };
  $("#reveal").onclick = () => revealNext();
  $("#save").onclick = async () => {
    const a = current.ai, notes = a && a.text && !a.running ? aiNotes(a) : "";
    const rd = await api("/api/journal", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: $("#q").value, spread: current.spread, cards: current.cards.map(x => x.card.id), notes }) });
    current.savedId = rd.id; current.savedNotes = !!notes;
    $("#save").textContent = "Saved"; $("#save").disabled = true; };
  function revealNext(){ if (!current) return; current.revealed = Math.min(current.revealed + 1, current.cards.length);
    if (current.revealed === current.cards.length){ $("#reveal").disabled = true; $("#save").disabled = false; $("#save").textContent = "Save to journal"; }
    else $("#reveal").disabled = false;
    if (current.spread === "one" || current.revealed === current.cards.length) current.revealed = current.cards.length;
    lay(); }
  addEventListener("resize", lay, { once: true });
  lay();
}
function layout(s){
  $("#about").textContent = s.about;
  const T = $("#table"); const W = T.clientWidth - 30;
  const maxx = Math.max(...s.positions.map(p => p.x)) + 1, maxy = Math.max(...s.positions.map(p => p.y)) + 1;
  const cw = Math.min(170, W / maxx, (innerHeight * .9) / (maxy * 1.6 + .3)), ch = cw * 1.6;
  T.style.height = (maxy * ch + 50) + "px";
  const ox = (T.clientWidth - maxx * cw) / 2;
  T.innerHTML = s.positions.map((p, i) => {
    const it = current && current.cards[i];
    const shown = it && i < current.revealed;
    const cross = s.key === "celtic" && i === 1;
    return `<div class="slot ${cross ? "cross" : ""}" style="left:${ox + p.x * cw}px;top:${14 + p.y * ch}px;width:${cw * .92}px" data-i="${i}">
      ${shown ? `<span class="tcard ${i === selected ? "sel" : ""}">${face(it.card)}</span>` : it ? backEl() : `<span class="tcard" style="background:transparent;border:1.5px dashed #3a3f70;box-shadow:none"></span>`}
      ${cross ? "" : `<div class="lab">${esc(p.label)}</div>`}
      ${shown && it.dignity ? `<div class="dig">${esc(it.dignity[0])}</div>` : ""}</div>`; }).join("");
  T.querySelectorAll(".slot").forEach(el => el.onclick = () => { const i = +el.dataset.i; if (current && i < current.revealed){ selected = i; layout(s); side(s, i); } });
  if (current && current.revealed === current.cards.length && selected < 0) summary(s);
}
function summary(s){
  $("#side").innerHTML = `<h2>The reading</h2><p class="muted small">${esc(current.thelemic)}</p>${current.question ? `<p><i>${esc(current.question)}</i></p>` : ""}
   <ol style="padding-left:1.2em">${current.cards.map((x, i) => `<li><b>${esc(s.positions[i].label)}</b>: <a href="#" data-i="${i}">${esc(x.card.name)}</a>${x.dignity ? ` <span class="dig">(${esc(x.dignity[0])})</span>` : ""}</li>`).join("")}</ol>${aiPanel()}`;
  $("#side").querySelectorAll("a[data-i]").forEach(a => a.onclick = e => { e.preventDefault(); selected = +a.dataset.i; layout(s); side(s, selected); });
  wireAi();
  if (!current.ai) aiCheck().then(() => { if (current && selected < 0 && !$(".ai") && AI?.available && $("#side ol")) summary(s); });
}

/* ---------- AI interpretation through Ollama (optional: hidden without it) ---------- */
let AI = null, aiChecked = 0;
async function aiCheck(){
  if (Date.now() - aiChecked < 30000) return AI;
  aiChecked = Date.now();
  try { AI = await api("/api/ai/status"); } catch (e) { AI = null; }
  return AI;
}
const aiLink = s => `#/read/${encodeURIComponent(s.book_id)}/${s.page}`;
const aiCited = (a, text) => { const n = new Set([...text.matchAll(/\[(\d+)\]/g)].map(m => +m[1])); return a.sources.filter(s => n.has(s.n)); };
function aiHtml(a){
  const src = Object.fromEntries(a.sources.map(s => [s.n, s]));
  return esc(a.text).split(/\n\s*\n/).map(p => p.trim()).filter(Boolean).map(p => `<p>${p
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>")
    .replace(/\[(\d+)\]/g, (m, n) => src[n] ? `<a class="cite" href="${aiLink(src[n])}" title="${esc(src[n].title)}, p. ${src[n].page}">[${n}]</a>` : m)}</p>`).join("");
}
function aiBody(a){
  const used = a.running ? [] : aiCited(a, a.text);
  return (a.error ? `<p class="dig">${esc(a.error)}</p>` : "")
    + (a.text ? `<div class="interp">${aiHtml(a)}</div>` : a.running ? `<p class="muted">Reading the passages in your books…</p>` : "")
    + (used.length ? `<h3>Sources</h3><ol class="small srcs">${used.map(s => `<li value="${s.n}"><a href="${aiLink(s)}">${esc(s.title)}</a> <span class="muted">p. ${s.page} · for ${esc(s.card)}</span></li>`).join("")}</ol>` : "")
    + (a.text && !a.running ? `<p class="muted small">Interpreted by ${esc(a.model)} on this computer. ${current?.savedId ? "Added to the saved reading's notes." : "Saving the reading keeps it in the notes."}</p>` : "");
}
function aiNotes(a){
  const used = aiCited(a, a.text);
  return a.text.trim() + (used.length ? "\n\nSources:\n" + used.map(s => `[${s.n}] ${s.title}, p. ${s.page}`).join("\n") : "")
    + `\n\n(Interpreted by ${a.model} through Ollama.)`;
}
function aiPanel(){
  const a = current.ai;
  if (!AI?.available && !a) return "";
  const models = AI?.models || [], chosen = localStorage.getItem("aiModel");
  const pick = models.includes(chosen) ? chosen : AI?.model;
  return `<div class="ai"><div class="row">
    <button id="interp">${a?.running ? "Stop" : a?.text ? "Interpret again" : "Interpret with Ollama"}</button>
    ${models.length > 1 ? `<select id="aimodel" title="Model">${models.map(m => `<option ${m === pick ? "selected" : ""}>${esc(m)}</option>`).join("")}</select>` : `<span class="muted small">${esc(pick || "")}</span>`}</div>
    <div id="aiout">${a ? aiBody(a) : ""}</div></div>`;
}
function wireAi(){
  const b = $("#interp"); if (!b) return;
  const m = $("#aimodel"); if (m) m.onchange = () => localStorage.setItem("aiModel", m.value);
  b.onclick = () => current.ai?.running ? current.ai.ctrl.abort() : interpret();
}
async function interpret(){
  const reading = current;
  const a = reading.ai = { running: true, text: "", sources: [], model: "", error: "", ctrl: new AbortController() };
  const paint = () => { if (current === reading && selected < 0 && $("#aiout")){ $("#aiout").innerHTML = aiBody(a); $("#interp").textContent = a.running ? "Stop" : "Interpret again"; } };
  paint();
  try {
    const r = await fetch("/api/ai/reading", { method: "POST", headers: { "Content-Type": "application/json" }, signal: a.ctrl.signal,
      body: JSON.stringify({ spread: reading.spread, cards: reading.cards.map(x => x.card.id), question: reading.question || "",
        model: $("#aimodel")?.value || localStorage.getItem("aiModel") || "" }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    const rd = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    for (;;){
      const { value, done } = await rd.read(); if (done) break;
      buf += dec.decode(value, { stream: true });
      let i; while ((i = buf.indexOf("\n")) >= 0){
        const line = buf.slice(0, i); buf = buf.slice(i + 1); if (!line.trim()) continue;
        const m = JSON.parse(line);
        if (m.sources){ a.sources = m.sources; a.model = m.model; }
        if (m.t) a.text += m.t;
        if (m.error) a.error = m.error;
      }
      paint();
    }
  } catch (e) { if (e.name !== "AbortError") a.error = e.message; else if (a.text) a.text += " …"; }
  a.running = false;
  if (reading.savedId && a.text && !reading.savedNotes){
    try { await api(`/api/journal/${reading.savedId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ notes: aiNotes(a) }) }); reading.savedNotes = true; } catch (e) {}
  }
  paint();
}
async function side(s, i){
  const it = current.cards[i], c = await api(`/api/card/${it.card.id}?hits=4`);
  $("#side").innerHTML = `<p class="muted small">${esc(s.positions[i].label)}: ${esc(s.positions[i].meaning)}</p>
   <h2>${esc(c.name)}</h2>${it.dignity ? `<p class="dig">${esc(it.dignity[0])}: ${esc(it.dignity[1])}</p>` : ""}
   ${corr(c)}<p><i>${esc(c.keywords.join(" · "))}</i></p><p>${esc(c.meaning)}</p>
   <p><a href="#/cards/${c.id}">Everything about ${esc(c.name)} →</a></p>
   <h3>In your books</h3>${hits(c.passages)}<p><a href="#" id="back">← The whole reading</a></p>`;
  $("#back").onclick = e => { e.preventDefault(); selected = -1; layout(s); summary(s); };
}
function corr(c){
  const rows = [];
  if (c.arcana === "major"){ rows.push(["Atu", c.number], ["Hebrew letter", `${c.hebrew_name} ${c.hebrew}`], ["Path", `${c.path}: ${c.path_between.join(" – ")}`], ["Attribution", `${c.glyph} ${c.attribution}`]); }
  else { rows.push(["Title", c.title], ["Element", c.element]); if (c.sephira) rows.push(["Sephira", `${c.sephira} ${c.sephira_name}`]);
    if (c.attribution && c.attribution.includes(" in ")) rows.push(["Decan", `${c.glyph} ${c.attribution}`]);
    if (c.map_zodiac) rows.push(["Rules", c.map_zodiac]); }
  return `<dl class="corr">${rows.map(([a, b]) => `<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join("")}</dl>${c.note ? `<p class="muted small">${esc(c.note)}</p>` : ""}`;
}
const hits = list => list.length ? list.map(h => `<div class="hit"><a class="t" href="#/read/${h.book_id}/${h.page}">${esc(h.title)}</a> <span class="muted small">p. ${h.page}</span><div class="s">${h.snippet}</div></div>`).join("") : `<p class="muted">No passages found.</p>`;

async function cards(id = "atu-0"){
  const groups = [["Atu", CARDS.filter(c => c.arcana === "major")], ...["Wands","Cups","Swords","Disks"].map(s => [s, CARDS.filter(c => c.suit === s)])];
  if (!$(".cards")){
    view.innerHTML = `<div class="cards"><nav class="clist" aria-label="Cards">${groups.map(([g, l]) => `<h4>${g}</h4>` + l.map(c => `<a href="#/cards/${c.id}" data-id="${c.id}">${c.arcana === "major" ? c.number + " " : ""}${esc(c.name)}${/^\d+$/.test(c.number) && c.number !== "1" ? ` <span class="muted">– ${esc(c.title)}</span>` : ""}</a>`).join("")).join("")}</nav>
     <div class="big" id="big"></div><article id="info"></article></div>`;
  }
  view.querySelectorAll(".clist a").forEach(a => a.toggleAttribute("aria-current", a.dataset.id === id));
  view.querySelector(`.clist a[data-id="${id}"]`)?.scrollIntoView({ block: "nearest" });
  const scope = localStorage.getItem("scope") || "core";
  const c = await api(`/api/card/${id}?hits=12&scope=${scope}`);
  $("#big").innerHTML = `<span class="tcard">${face(c)}</span>`;
  const groupsR = {};
  c.refs.forEach(r => (groupsR[r.source] ||= []).push(r));
  $("#info").innerHTML = `<h1>${esc(c.name)}</h1>${corr(c)}<p><i>${esc(c.keywords.join(" · "))}</i></p><p>${esc(c.meaning)}</p>
    <h2 style="margin-top:22px">In Crowley's books</h2>
    ${c.refs.length ? `<ul class="refs">${Object.entries(groupsR).map(([src, rs]) => `<li class="src">${esc(src)}</li>` + rs.map(ref).join("")).join("")}</ul>` : `<p class="muted">No source map for this card.</p>`}
    <h2 style="margin-top:22px">Passages that name this card</h2>
    <div class="row small"><label><input type="radio" name="scope" value="core" ${scope === "core" ? "checked" : ""}> Thelema &amp; Crowley</label>
     <label><input type="radio" name="scope" value="all" ${scope === "all" ? "checked" : ""}> The whole library</label></div>
    ${hits(c.passages)}`;
  $("#info").querySelectorAll("input[name=scope]").forEach(r => r.onchange = () => { localStorage.setItem("scope", r.value); cards(id); });
}
function ref(r){
  const links = [];
  if (r.verse){ const [ch, v] = r.verse.split(":"); links.push(`<a href="#/al/${ch}/${v}">verse &amp; passages</a>`); }
  if (r.book_id && r.page){ links.push(`<a href="/files/${r.book_id}#page=${r.page}" target="_blank" rel="noopener">open the book at this page</a>`, `<a href="#/read/${r.book_id}/${r.page}">read the text</a>`); }
  else if (r.book_id) links.push(`<a href="/files/${r.book_id}" target="_blank" rel="noopener">open the book</a>`);
  const pp = r.printed ? ` · printed p. ${r.printed[0]}${r.printed[1] !== r.printed[0] ? "–" + r.printed[1] : ""}` : "";
  return `<li><div>${esc(r.locator)}<span class="muted small">${pp}</span></div><div class="b">${esc(r.basis)}${r.note ? " — " + esc(r.note) : ""}</div>${links.length ? `<div class="small">${links.join(" · ")}</div>` : r.book_id === null ? `<div class="small muted">That book isn't in this build.</div>` : ""}</li>`;
}

let FOLDERS = null;
async function library(folder = "", q = ""){
  FOLDERS ||= await api("/api/folders");
  view.innerHTML = `<div class="lib"><aside><h2>Library</h2><p class="muted small">${STATUS.books} files · ${STATUS.searchable} searchable</p>
    <nav class="folders"><a href="#/library" ${!folder ? "aria-current" : ""}>Everything <span>${STATUS.books}</span></a>${FOLDERS.map(f => `<a href="#/library/${encodeURIComponent(f.folder)}" ${folder === f.folder ? "aria-current" : ""}>${esc(f.folder)} <span>${f.books}</span></a>`).join("")}</nav></aside>
    <section><form class="row" id="sf"><input id="sq" class="grow" placeholder='Search ${folder ? esc(folder) : "the whole library"} — use "quotes" for a phrase, OR, word*' value="${esc(q)}"><button>Search</button></form>
    <div id="res"></div></section></div>`;
  $("#sf").onsubmit = e => { e.preventDefault(); location.hash = `#/library/${encodeURIComponent(folder)}/${encodeURIComponent($("#sq").value)}`; };
  if (q){ const r = await api(`/api/search?q=${encodeURIComponent(q)}&folder=${encodeURIComponent(folder)}`); $("#res").innerHTML = `<h3>${r.length >= 40 ? "First 40 results" : r.length + " results"}</h3>` + hits(r); return; }
  const books = await api(`/api/books?folder=${encodeURIComponent(folder)}`);
  $("#res").innerHTML = `<table class="books"><tr><th>Title</th><th>Folder</th><th></th></tr>${books.map(b => `<tr><td>${b.indexed ? `<a href="#/read/${b.id}/1">${esc(b.title)}</a>` : esc(b.title)}
     <div class="small"><a href="/files/${b.id}" target="_blank" rel="noopener">open original</a>${b.kind === "liber-al" ? ` · <span class="tag">Liber AL</span>` : ""}</div></td>
     <td class="muted small">${esc(b.path.split("/").slice(0, -1).join(" / "))}</td><td><span class="tag">${esc(b.fmt)}</span>${b.indexed ? "" : ` <span class="tag" title="${esc(b.note)}">not searchable</span>`}</td></tr>`).join("")}</table>`;
}

async function read(bid, page = "1"){
  page = +page || 1;
  const p = await api(`/api/book/${bid}/page/${page}`);
  const unit = p.fmt === "pdf" ? "Page" : "Section";
  view.innerHTML = `<div class="reader"><p><a href="javascript:history.back()">← Back</a></p><h1>${esc(p.title)}</h1>
   <div class="row"><button class="ghost" id="prev" ${page <= 1 ? "disabled" : ""}>← ${unit} ${page - 1}</button>
    <span class="grow muted" style="text-align:center">${unit} ${page} of ${p.pages}</span>
    <button class="ghost" id="next" ${page >= p.pages ? "disabled" : ""}>${unit} ${page + 1} →</button></div>
   <p class="small"><a href="/files/${bid}${p.fmt === "pdf" ? "#page=" + page : ""}" target="_blank" rel="noopener">Open the original${p.fmt === "pdf" ? " at this page" : ""}</a></p>
   <pre>${esc(p.text) || '<span class="muted">No text on this page (it may be a picture or a blank page).</span>'}</pre></div>`;
  $("#prev").onclick = () => location.hash = `#/read/${bid}/${page - 1}`;
  $("#next").onclick = () => location.hash = `#/read/${bid}/${page + 1}`;
}

async function al(ch, v){
  view.innerHTML = `<h1>Liber AL vel Legis</h1><form class="row" id="af"><input id="ref" placeholder="Verse, e.g. I:57 or 2:9" value="${ch ? esc(["", "I", "II", "III"][ch] + ":" + v) : ""}"><button>Look up</button></form><div id="ar" style="margin-top:16px"></div>`;
  $("#af").onsubmit = e => { e.preventDefault(); const m = $("#ref").value.trim().match(/^(III|II|I|[123])\s*[:., ]\s*(\d{1,2})$/i);
    if (!m) { $("#ar").innerHTML = `<p class="muted">Type a chapter and verse, like I:57.</p>`; return; }
    const c = ({ I: 1, II: 2, III: 3 })[m[1].toUpperCase()] || +m[1]; location.hash = `#/al/${c}/${+m[2]}`; };
  if (!STATUS.liber_al){ $("#ar").innerHTML = `<p class="muted">No copy of Liber AL was recognised in the library.</p>`; return; }
  if (!ch){ const all = await api("/api/al");
    $("#ar").innerHTML = [1, 2, 3].map(c => `<h2>Chapter ${["", "I", "II", "III"][c]}</h2>` + all.filter(x => x.ch === c).map(x => `<p><a href="#/al/${x.ch}/${x.v}"><b>${x.v}.</b></a> ${esc(x.text)}</p>`).join("")).join(""); return; }
  const r = await api(`/api/al/${ch}/${v}`);
  $("#ar").innerHTML = `<div class="panel"><div class="muted">AL ${esc(r.ref)}</div><p class="verse">${esc(r.text)}</p>
    ${r.cards.length ? `<p class="small">Cards linked to this verse: ${r.cards.map(c => `<a href="#/cards/${c.id}">${esc(c.name)}</a>`).join(", ")}</p>` : ""}
    <div class="row small"><a href="#/al/${ch}/${Math.max(1, +v - 1)}">← previous</a><span class="grow"></span><a href="#/al">all verses</a><span class="grow"></span><a href="#/al/${ch}/${+v + 1}">next →</a></div></div>
    <h2 style="margin-top:20px">Passages that quote or cite it</h2>${hits(r.passages)}`;
}

async function journal(){
  const list = await api("/api/journal");
  view.innerHTML = `<div class="journal"><h1>Journal</h1><p class="muted small">Kept in the container's /data volume, in the same format as the desktop app's journal.</p>${list.length ? "" : `<p class="muted">No saved readings yet.</p>`}
   ${list.map(r => { const sp = SPREADS.find(s => s.key === r.spread); return `<div class="entry" data-id="${r.id}"><div>
     <h3 style="margin-top:0">${esc(r.question || sp?.name || r.spread)}</h3><div class="muted small">${esc(r.time.replace("T", " "))} · ${esc(r.thelemic)}</div>
     <div class="thumbs" style="margin-top:10px">${r.cards.map((id, i) => { const c = byId(id); return c ? `<div title="${esc(sp?.positions[i]?.label || "")}">${cardEl(c)}</div>` : ""; }).join("")}</div>
     <p class="small">${r.cards.map((id, i) => `${esc(sp?.positions[i]?.label || i + 1)}: ${esc(byId(id)?.name || id)}`).join(" · ")}</p></div>
     <div><textarea placeholder="Notes">${esc(r.notes)}</textarea><div class="row"><button class="ghost save">Save notes</button><button class="ghost del">Delete</button></div></div></div>`; }).join("")}</div>`;
  view.querySelectorAll(".entry").forEach(el => {
    const id = el.dataset.id;
    $(".save", el).onclick = async () => { await api(`/api/journal/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ notes: $("textarea", el).value }) }); $(".save", el).textContent = "Saved"; };
    $(".del", el).onclick = async () => { if (confirm("Delete this reading?")){ await api(`/api/journal/${id}`, { method: "DELETE" }); journal(); } };
  });
}

/* ---------- start ---------- */
(async () => {
  [CARDS, SPREADS, STATUS] = await Promise.all([api("/api/cards"), api("/api/spreads"), api("/api/status")]);
  const tick = async () => { try { $("#tdate").textContent = (await api("/api/today")).short; } catch (e) {} };
  tick(); setInterval(tick, 60000);
  addEventListener("hashchange", route); route();
})();
