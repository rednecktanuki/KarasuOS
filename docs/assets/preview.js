// A pretend KarasuOS desktop. It draws page parts only: no commands run, nothing is saved or sent.
const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids); return e; };
const btn = (cls, label, act, ...kids) => { const b = el("button", cls, ...(kids.length ? kids : [label])); b.type = "button"; if (kids.length) b.setAttribute("aria-label", label); b.onclick = act; return b; };
const svg = (html, size = 40) => { const t = document.createElement("template"); t.innerHTML = `<svg viewBox="0 0 48 48" width="${size}" height="${size}" aria-hidden="true">${html}</svg>`; return t.content.firstChild; };
const folder = () => svg('<path d="M4 11h15l4 5h21v24a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3z" fill="#2f74c9"/><path d="M4 19h40v21a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3z" fill="#5aa2ee"/>');
const paper = () => svg('<path d="M11 4h18l9 9v31H11z" fill="#eef3ff"/><path d="M29 4l9 9h-9z" fill="#a9bfe8"/><path d="M16 21h17M16 27h17M16 33h11" stroke="#7c93c8" stroke-width="2.4"/>');
const shell = () => svg('<rect x="3" y="7" width="42" height="34" rx="4" fill="#1a2350" stroke="#9db4ff" stroke-width="2"/><path d="m10 17 7 6-7 6M21 31h11" fill="none" stroke="#e9eefb" stroke-width="3"/>', 28);

export function open(place, root, lines, done) {
  const css = document.createElement("link"); css.rel = "stylesheet"; css.href = root + "assets/preview.css"; document.head.append(css);
  const img = (n, w = 240, h = 291) => { const i = el("img"); i.src = `${root}assets/img/${n}`; i.alt = ""; i.width = w; i.height = h; return i; };
  const desk = el("div", "kd"); desk.setAttribute("role", "application"); desk.setAttribute("aria-label", "KarasuOS desktop preview"); desk.tabIndex = -1;
  const paperOn = (n) => { desk.style.backgroundImage = `url(${root}assets/img/wall-${n}.webp)`; };
  let top = 10, wall = "karasu-wide"; const wins = {};
  paperOn(wall);

  // windows
  function win(id, title, fill, x, y) {
    let w = wins[id];
    if (!w) {
      const head = el("div", "kd-top"), h = el("h2", "", title), body = el("div", "kd-in"); w = wins[id] = el("section", "kd-win", head, body);
      h.tabIndex = 0; h.setAttribute("aria-label", `${title}. Arrow keys move this window`); w.setAttribute("aria-label", title);
      const task = btn("", title, () => { w.hidden = !w.hidden && w.style.zIndex == top; if (!w.hidden) front(); else task.focus(); }); task.classList.add("task");
      const front = () => { w.style.zIndex = ++top; };
      const move = (nx, ny) => { w.style.left = Math.max(-w.offsetWidth + 90, Math.min(desk.clientWidth - 60, nx)) + "px"; w.style.top = Math.max(0, Math.min(desk.clientHeight - 90, ny)) + "px"; };
      head.append(h, btn("", "Minimize " + title, () => { w.hidden = true; task.focus(); }, "\u2013"), btn("", "Close " + title, () => { w.remove(); task.remove(); delete wins[id]; start.focus(); }, "\u00d7"));
      head.onpointerdown = (e) => { if (e.target.closest("button")) return; const ox = e.clientX - w.offsetLeft, oy = e.clientY - w.offsetTop; head.setPointerCapture(e.pointerId); head.onpointermove = (m) => move(m.clientX - ox, m.clientY - oy); head.onpointerup = head.onpointercancel = () => { head.onpointermove = null; }; };
      h.onkeydown = (e) => { const d = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] }[e.key]; if (d) { e.preventDefault(); move(w.offsetLeft + d[0], w.offsetTop + d[1]); } };
      w.addEventListener("pointerdown", front); w.addEventListener("focusin", front);
      fill(body); desk.append(w); bar.insertBefore(task, clock); w.front = front; move(x, y);
    }
    w.hidden = false; w.front(); menu.hidden = true; start.setAttribute("aria-expanded", "false"); w.querySelector("h2").focus({ preventScroll: true });
  }
  const text = (t) => (b) => b.append(...t.map((x) => el("p", "", x)));
  const files = () => win("files", "Home", (b) => {
    const ul = el("ul", "kd-files");
    for (const n of ["Desktop", "Documents", "Downloads", "Music", "Pictures", "Videos"]) ul.append(el("li", "", btn("", n, () => toast(n, "This folder is empty. It's a preview, after all."), folder(), n)));
    ul.append(el("li", "", btn("", "read me.txt", () => win("note", "read me.txt", text(["You opened the file marked read me. We're going to get along.", "Karasu"]), 170, 150), paper(), "read me.txt"))); b.append(ul);
  }, 250, 60);
  const terminal = () => win("term", "Terminal", (b) => {
    b.classList.add("kd-term"); const out = el("div"), f = el("form"), i = el("input"); out.setAttribute("role", "log"); i.setAttribute("aria-label", "Command"); i.autocomplete = "off"; i.spellcheck = false; i.maxLength = 80;
    const put = (t, who) => { const l = el("div"); if (who) l.append(el("i", "", who + ": ")); l.append(t); out.append(l); };
    const know = { help: "Try: karasu, fastfetch, ls, date, karasu checkup, clear", ls: "Desktop  Documents  Downloads  Music  Pictures  Videos  'read me.txt'", fastfetch: "KarasuOS (preview)\nBase    Void Linux\nDesktop Xfce\nMemory  enough, for once", "karasu checkup": "Memory, disk and processor all have room. It's a preview. They'd better.", "karasu learn": "Eight lessons. They're in the real one.", sudo: "Nice try." };
    f.append("karasuos ~ $", i); f.onsubmit = (e) => { e.preventDefault(); const c = i.value.trim(); i.value = ""; if (c === "clear") return out.replaceChildren(); put("karasuos ~ $ " + c); if (!c) return;
      if (c === "karasu") put(lines.pokes[Math.floor(Math.random() * 3)][1], "Karasu"); else if (c === "date") put(new Date().toLocaleString()); else put(know[c] || (c.startsWith("sudo") ? know.sudo : /\brm\b/.test(c) ? "Not even in a preview." : `${c.split(" ")[0]}: not in this preview. Type help.`)); f.scrollIntoView({ block: "nearest" }); };
    put("Cold out. The laptop's warm, at least.", "Karasu"); b.append(out, f); b.onclick = () => i.focus(); setTimeout(() => i.focus({ preventScroll: true }));
  }, 300, 110);
  const settings = () => win("set", "KarasuOS Settings", (b) => {
    const walls = el("div", "kd-walls"); walls.setAttribute("role", "group"); walls.setAttribute("aria-label", "Wallpaper");
    for (const [n, t] of [["karasu-wide", "Karasu"], ["sea", "Sea"], ["midnight", "Midnight"]]) { const p = btn("", t, () => { wall = n; paperOn(n); for (const o of walls.children) o.setAttribute("aria-pressed", String(o === p)); speak(["idle", n === "karasu-wide" ? "That one has a good view." : "No me on this one. Fine. It's peaceful."]); }, img(`wall-${n}.webp`, 1280, 720)); p.setAttribute("aria-pressed", String(n === wall)); walls.append(p); }
    const size = el("input"); size.type = "range"; size.min = 60; size.max = 190; size.value = her.offsetWidth; size.oninput = () => { her.style.width = size.value + "px"; };
    const box = (t, on, act) => { const c = el("input"); c.type = "checkbox"; c.checked = on; c.onchange = () => act(c.checked); return el("label", "", c, " " + t); };
    b.append(el("h3", "", "Wallpaper"), walls, el("h3", "", "Karasu"), el("label", "", "Size", size), box("Show Karasu", !her.hidden, (v) => { her.hidden = !v; if (!v && said) said.remove(); }), el("h3", "", "Status panel"), box("Show the status panel", !stat.hidden, (v) => { stat.hidden = !v; }), btn("chip", "Show a notification", () => toast("Battery at 20%", "Plug me in when you get a second.")));
  }, 280, 40);
  const about = () => win("about", "About this preview", text(["KarasuOS, make computing personal again.", "This preview copies the look of the real desktop. The real one has more settings, more sounds, and a better memory."]), 330, 170);

  // Karasu
  let said = null, poke = 0, gone;
  const her = btn("kd-her", "Karasu", () => speak(lines.pokes[poke++ % lines.pokes.length]), img("chibi-idle.webp"));
  function speak([mood, t]) { if (her.hidden) return; if (said) said.remove(); her.firstChild.src = `${root}assets/img/chibi-${mood}.webp`; const words = el("p"); said = el("div", "kd-say", el("b", "", "Karasu"), words); said.setAttribute("role", "status"); desk.append(said); words.textContent = t; clearTimeout(gone); gone = setTimeout(() => { if (said) said.remove(); her.firstChild.src = `${root}assets/img/chibi-idle.webp`; }, 9000); }
  function toast(t, more) { for (const o of desk.querySelectorAll(".kd-toast")) o.remove(); const words = el("p", "", more), n = el("div", "kd-toast", el("strong", "", t), words); n.setAttribute("role", "status"); desk.append(n); setTimeout(() => n.remove(), 6000); }

  // panel, menu, icons
  const time = el("b"), day = el("span"), rows = el("dl"); const stat = el("div", "kd-stat", time, day, rows);
  for (const [t, v, n] of [["Processor", 4, "4%"], ["Memory", 24, "0.9 / 3.8 GB"], ["Storage", 38, "19 GB free"]]) { const m = el("meter"); m.max = 100; m.value = v; m.setAttribute("aria-label", t); const d = el("div", "", el("dt", "", t), el("dd", "", n)); d.append(el("dd", "kd-m", m)); rows.append(d); }
  const clock = el("span", "clock"), start = btn("", "Menu", () => { menu.hidden = !menu.hidden; start.setAttribute("aria-expanded", String(!menu.hidden)); if (!menu.hidden) menu.querySelector("button").focus(); }, img("orb.webp", 96, 96)); start.setAttribute("aria-expanded", "false");
  const bar = el("div", "kd-bar", start, btn("", "Files", files, folder()), btn("", "Terminal", terminal, shell()), clock);
  const menu = el("div", "kd-menu", btn("", "File Manager", files), btn("", "Terminal", terminal), btn("", "KarasuOS Settings", settings), btn("", "About this preview", about), btn("", "Close the preview", close)); menu.hidden = true;
  const tick = () => { const n = new Date(); time.textContent = clock.textContent = n.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); day.textContent = n.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }); }; tick(); const timer = setInterval(tick, 5000);
  desk.addEventListener("keydown", (e) => { if (e.key === "Escape" && !menu.hidden) { menu.hidden = true; start.setAttribute("aria-expanded", "false"); start.focus(); } });
  desk.addEventListener("pointerdown", (e) => { if (!menu.contains(e.target) && !start.contains(e.target)) { menu.hidden = true; start.setAttribute("aria-expanded", "false"); } });
  desk.append(btn("kd-icon", "Home", files, folder(), "Home"), btn("kd-icon", "Settings", settings, img("orb.webp", 40, 40), "Settings"), stat, her, menu, bar);
  for (const i of desk.querySelectorAll(".kd-icon img")) { i.style.cssText = "width:2.4rem;height:2.4rem;margin:0 auto .2rem"; }
  const before = [...place.childNodes], end = el("p", "kd-end", btn("chip", "Close the preview", close));
  function close() { clearInterval(timer); clearTimeout(gone); css.remove(); place.replaceChildren(...before); done(); const b = place.querySelector("#start"); if (b) { b.disabled = false; b.textContent = "Start the preview"; b.focus(); } }
  css.onload = () => { place.replaceChildren(desk, end); desk.scrollIntoView({ block: "center" }); desk.focus({ preventScroll: true }); setTimeout(() => speak(["idle", "So this is the place. Not bad. I'm Karasu. I'll stay out of your way, mostly."]), 500); };
}
