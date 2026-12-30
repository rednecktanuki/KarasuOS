// Karasu on the website, the copy button and the preview's start button.
// Everything still works without this file. Her words are in dialogue.json.
"use strict";
(() => {
  const body = document.body, root = body.dataset.root, page = body.dataset.page;
  const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  // Two small notes in this browser only: is she hidden, has she said hello
  const note = {
    get: (k) => { try { return localStorage.getItem("karasu-" + k); } catch { return null; } },
    set: (k, v) => { try { v === null ? localStorage.removeItem("karasu-" + k) : localStorage.setItem("karasu-" + k, v); } catch { /* private window */ } },
  };
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const pic = (face) => `${root}assets/img/chibi-${face}.webp`;
  let lines = null, box = null, her, say, poke = 0, resting;

  function face(name) { her.firstChild.src = pic(name); }
  function hop() { if (calm.matches) return; her.classList.remove("kc-hop"); void her.offsetWidth; her.classList.add("kc-hop"); }
  function shut() { if (say) { const had = say.contains(document.activeElement); say.remove(); say = null; if (had && her) her.focus(); } clearTimeout(resting); if (her) face("idle"); }
  function speak([mood, text], buttons = [], stay = false) {
    if (say) say.remove();
    clearTimeout(resting);
    say = make("div", "kc-say"); const words = make("div"); words.setAttribute("role", "status");
    const x = make("button", "kc-x", "\u00d7"); x.type = "button"; x.setAttribute("aria-label", "Close"); x.onclick = shut;
    say.append(words, x);
    for (const [label, act] of buttons) { const b = make("button", "", label); b.type = "button"; b.onclick = act; say.append(b); }
    box.prepend(say); words.append(make("p", "", text)); // added after, so screen readers announce it
    face(mood); hop();
    if (!stay) resting = setTimeout(() => { if (say && !say.matches(":hover, :focus-within")) shut(); }, 14000);
  }
  function menu() {
    speak(["idle", "Need a hand? Pick one. I'll try to sound helpful."], [...lines.help.map((h) => [h.ask, () => speak([h.face, h.say], [[h.label, () => { location.href = root + h.go; }], ["Something else", menu]], true)]), ["Hide Karasu", hide]], true);
  }
  function hide() { note.set("hidden", "1"); box.remove(); box = say = her = null; back(true); }
  function back(focus) {
    box = make("div", "kc"); const b = make("button", "kc-back", "Show Karasu"); b.type = "button";
    b.onclick = () => { note.set("hidden", null); box.remove(); appear(); speak(["embarrassed", "You brought me back. ...Good."], [["Need a hand?", menu]]); her.focus(); };
    box.append(b); body.append(box); if (focus) b.focus();
  }
  function appear() {
    box = make("aside", "kc"); box.setAttribute("aria-label", "Karasu, the site guide");
    her = make("button", "kc-her"); her.type = "button"; her.setAttribute("aria-label", "Talk to Karasu");
    const im = make("img"); im.src = pic("idle"); im.alt = ""; im.width = 240; im.height = 291; her.append(im);
    her.onclick = () => { if (say && poke === 0) { menu(); poke = 1; return; } const p = lines.pokes[poke++ % lines.pokes.length]; speak(p, [["Need a hand?", menu], ["Hide Karasu", hide]]); };
    box.append(her); body.append(box);
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && say) shut(); });

  function start() {
    if (note.get("hidden")) return back(false);
    // On small screens she waits until you scroll, so she never stands on the first button
    if (innerWidth < 760 && page !== "lost" && scrollY < innerHeight * 0.7) return addEventListener("scroll", function later() { if (scrollY > innerHeight * 0.7) { removeEventListener("scroll", later); if (!box) appear(); } }, { passive: true });
    appear();
    const mine = lines.pages[page] || lines.pages.home, met = note.get("met");
    if (innerWidth < 760 && page !== "lost") return;
    speak(mine[met && mine[1] ? 1 : 0], met ? [["Need a hand?", menu]] : [["Need a hand?", menu], ["Hide Karasu", hide]]); note.set("met", "1");
  }

  // Meet Karasu: the faces become buttons
  function faces() {
    const list = document.getElementById("faces"), line = document.getElementById("line"); if (!list) return;
    for (const d of list.querySelectorAll(".face")) {
      const b = make("button", "face"); b.type = "button"; b.append(...d.childNodes); b.setAttribute("aria-pressed", "false"); d.replaceWith(b);
      const name = b.textContent.trim().toLowerCase();
      b.onclick = () => { for (const o of list.querySelectorAll("button")) o.setAttribute("aria-pressed", String(o === b)); line.textContent = lines.faces[name]; };
    }
  }

  for (const b of document.querySelectorAll("[data-copy]")) {
    if (!navigator.clipboard) continue;
    b.hidden = false;
    b.onclick = async () => { try { await navigator.clipboard.writeText(document.getElementById(b.dataset.copy).value); b.textContent = "Copied"; if (box && her) speak(lines.copied); } catch { document.getElementById(b.dataset.copy).select(); b.textContent = "Press Ctrl+C to copy"; } };
  }
  for (const m of document.querySelectorAll("details.menu")) document.addEventListener("click", (e) => { if (!m.contains(e.target)) m.open = false; });
  const go = document.getElementById("start");
  if (go) {
    go.hidden = false;
    go.onclick = async () => { go.disabled = true; go.textContent = "Starting\u2026"; try { const m = await import(new URL(root + "assets/preview.js", location.href)); if (box) { shut(); box.hidden = true; } m.open(document.getElementById("demo"), root, lines, () => { if (box) box.hidden = false; }); } catch { go.disabled = false; go.textContent = "It didn't load. Try again"; } };
  }
  const ready = fetch(root + "assets/dialogue.json").then((r) => r.json()).then((d) => { lines = d; faces(); });
  ready.then(() => setTimeout(start, 900)).catch(() => {});
  for (const b of document.querySelectorAll("[data-kc]")) b.onclick = () => { if (!lines) return; if (!her) { note.set("hidden", null); if (box) box.remove(); appear(); } menu(); };
})();
