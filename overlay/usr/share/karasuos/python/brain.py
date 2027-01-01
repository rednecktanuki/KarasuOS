"""Karasu without any AI: understands plain questions, answers from real readings, picks her lines.

Commands live in commands.json and lines in dialogue/*.txt. Nothing typed by a person is ever
run. "Open" commands can only start the fixed programs in LAUNCH.
"""
import datetime, difflib, json, math, random, re, time
from dataclasses import dataclass, field

import conf, machine

STATE = conf.HOME / "karasu/state.json"
LAUNCH = {
    "open_settings": ["karasu-settings"], "open_terminal": ["xfce4-terminal"],
    "open_browser": ["karasu-browser"], "open_files": ["thunar"],
    "open_downloads": ["thunar", "~/Downloads"], "open_editor": ["geany"], "open_tasks": ["xfce4-taskmanager"],
    "screenshot": ["karasu-screenshot"], "wallpaper": ["karasu-settings", "desktop"], "size": ["karasu-settings", "karasu"],
    "lock": ["xflock4"], "logout": ["xfce4-session-logout", "--logout"], "restart": ["xfce4-session-logout", "--reboot"],
    "shutdown": ["xfce4-session-logout", "--halt"], "trash": ["gio", "trash", "--empty"],
}
SPOKEN = {"open_settings": "Here are your settings! Make it yours.", "open_terminal": "", "open_browser": "Opening your browser!", "open_files": "Here are your files.",
          "open_downloads": "Here's your downloads folder.", "open_editor": "The editor's ready. Have fun!",
          "open_tasks": "Here's everything that's running.", "screenshot": "Say cheese!", "wallpaper": "Ooh, pick one you like! The wallpapers are on that page.",
          "size": "There's a slider for me on that page.", "lock": "Locked. I'll keep watch.", "logout": "Logging out. See you soon!", "restart": "Back in a minute!",
          "trash": "All emptied."}
MOODS = ("neutral", "amused", "sleepy", "curious", "annoyed", "embarrassed", "excited", "content")
MOOD_FACE = {"amused": "giggling", "sleepy": "sleepy", "curious": "confused", "annoyed": "annoyed", "embarrassed": "embarrassed", "excited": "excited", "content": "relieved"}
FEELS = {"compliment": "embarrassed", "cute": "embarrassed", "joke": "amused", "teasing": "amused", "thanks": "content", "pokes": "amused",
         "pokesmore": "embarrassed", "newhardware": "excited", "compiled": "content", "likeme": "embarrassed", "love": "embarrassed", "latenight": "sleepy",
         "happy": "excited", "usb": "curious", "anime": "excited", "retro": "excited"}
CRISIS = re.compile(r"\b(kill(ing)? my ?self|suicid\w*|end my life|want to die|don'?t want to (live|be alive)|hurt(ing)? my ?self|self.?harm|better off dead)\b")
CARE = ("I'm really glad you told me. You matter, and I want you to have real help with this, because I'm only an AI and can't be there with you. "
        "Please reach a person right now: someone you trust, or a crisis line. In the US you can call or text 988 at any hour. "
        "If you might act on it soon, call your local emergency number. Everything else can wait.")
STOP = set("a an and the is are am be to of on in for it its this that my me i you your do does did can could would will please just so with at really very kinda actually again now here there then".split())


@dataclass
class Reply:
    text: str = ""
    face: str = "speaking"
    command: str = ""
    action: str = ""                # a key of LAUNCH, or hide, quiet
    ask: str = ""                   # needs a yes before the action
    choices: list = field(default_factory=list)
    page: tuple = ()                # (title, body) of a note


def tidy(text):
    text = re.sub(r"[\u2018\u2019']", "", text.lower())
    text = re.sub(r"\b(what is|what s)\b", "whats", text)
    text = re.sub(r"\br\b", "are", re.sub(r"\bu\b", "you", text))
    text = re.sub(r"\byou are\b", "youre", re.sub(r"\bi am\b", "im", text))
    return re.sub(r"[^a-z0-9+#. ]+", " ", text).replace(".", " ").split()


def typo(word, near):
    """Is near what was meant? Short words that differ in one letter are usually other words: spice isn't space."""
    if word[0] != near[0]:
        return False
    if len(word) == len(near) and len(word) < 7 and sorted(word) != sorted(near) and near != "help":
        return False
    return True


class Registry:
    """Every command, and how people ask for it."""

    def __init__(self):
        data = json.loads((conf.SHARE / "commands.json").read_text(encoding="utf-8"))
        self.categories, self.commands = data["categories"], {c["id"]: c for c in data["commands"]}
        self.phrases = [(c["id"], tidy(p)) for c in data["commands"] for p in c["say"]]
        self.exact = {" ".join(p): i for i, p in self.phrases}
        count = {}
        for _, p in self.phrases:
            for w in set(p):
                count[w] = count.get(w, 0) + 1
        self.rare = {w: math.log(1 + len(self.phrases) / n) * (.25 if w in STOP else 1) for w, n in count.items()}

    def fix(self, word):
        if word in self.rare or word in STOP or len(word) < 3:
            return word
        near = difflib.get_close_matches(word, [w for w in self.rare if len(w) > 3 and abs(len(w) - len(word)) < 2], 1, {3: .85, 4: .74}.get(len(word), .78))
        return near[0] if near and typo(word, near[0]) else word

    def find(self, text):
        """(command id, how sure from 0 to 1)"""
        raw = [w for w in tidy(text) if w not in ("karasu", "um", "uh", "ok", "okay", "please", "pls")]
        said = [self.fix(w) for w in raw]
        if not said:
            return None, 0
        for form in (raw, said):
            if " ".join(form) in self.exact:
                return self.exact[" ".join(form)], 1
        have, best = set(said), (None, 0)
        weight = lambda ws: sum(self.rare.get(w, 5.5 if w not in STOP else .4) for w in ws)
        for cid, phrase in self.phrases:
            want = set(phrase)
            both = have & want
            if not both - STOP:
                continue
            sure = weight(both) / weight(have | want)
            if sure > best[1]:
                best = (cid, sure)
        return best


class Lines:
    """Her lines, with weights, rare finds and a memory of what she said lately."""

    def __init__(self):
        self.lines, self.recent = {}, []
        for f in sorted((conf.SHARE / "dialogue").glob("*.txt")) + sorted((conf.HOME / "karasu/dialogue").glob("*.txt")):
            here = None
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if re.fullmatch(r"\[\w+\]", line):
                    here = self.lines.setdefault(line[1:-1], [])
                elif line and here is not None:
                    m = re.search(r"\s*\{((?:e=|w=|rare|casual)[^{}]*)\}$", line)
                    tags = dict((t.split("=") + [""])[:2] for t in m[1].split()) if m else {}
                    try:
                        w = float(tags.get("w") or 1)
                    except ValueError:
                        w = 1
                    here.append({"t": line[:m.start()] if m else line, "e": tags.get("e"), "w": w, "rare": "rare" in tags, "casual": "casual" in tags})

    def pick(self, category, casual=True, fill=None):
        """(text, face)"""
        pool = [l for l in self.lines.get(category, []) if casual or not l["casual"]]
        fill = fill or {}
        pool = [l for l in pool if set(re.findall(r"\{(\w+)\}", l["t"])) <= set(fill)]
        if not pool:
            return "", None
        # Nothing comes back until the rest of its kind has been said. After that, the longest ago first.
        fresh = [l for l in pool if l["t"] not in self.recent] or sorted(pool, key=lambda l: self.recent.index(l["t"]))[:max(1, len(pool) // 3)]
        l = random.choices(fresh, [x["w"] for x in fresh])[0]
        self.recent = ([t for t in self.recent if t != l["t"]] + [l["t"]])[-400:]
        t = l["t"]
        for k, v in fill.items():
            t = t.replace("{" + k + "}", str(v))
        return t, l["e"]


class Mood:
    """A light mood that fades back to neutral. It never punishes anyone for being away."""
    HALF = 600

    def __init__(self, name="neutral", level=0.0, when=None):
        self.name, self.level, self.when = name if name in MOODS else "neutral", level, when or time.time()

    def now(self):
        left = self.level * .5 ** (max(0, time.time() - self.when) / self.HALF)
        return (self.name, left) if left > .15 else ("neutral", 0)

    def feel(self, name, much=.5):
        old, left = self.now()
        self.name, self.level, self.when = name, min(1, much + (left if old == name else 0)), time.time()


def season(d=None):
    d = d or datetime.date.today()
    if (d.month, d.day) in ((12, 31), (1, 1), (1, 2)):
        return "newyear"
    if d.month == 10 and d.day >= 29:
        return "halloween"
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 7: "summer", 8: "summer"}.get(d.month)


def part_of_day(h=None):
    h = datetime.datetime.now().hour if h is None else h
    return "latenight" if h < 5 or h >= 23 else "morning" if h < 11 else "afternoon" if h < 17 else "evening"


class Brain:
    def __init__(self):
        self.registry, self.lines, self.lost = Registry(), Lines(), 0
        self.asked = 0              # when she last ended on a question of her own
        try:
            self.shows = json.loads((conf.SHARE / "shows.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.shows = {}
        try:
            s = json.loads(STATE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            s = {}
        s = s if isinstance(s, dict) else {}
        num = lambda k: s.get(k) if isinstance(s.get(k), (int, float)) else 0
        self.first, self.seen = num("first"), num("seen")
        self.lines.recent = [t for t in s.get("recent", []) if isinstance(t, str)][-400:] if isinstance(s.get("recent"), list) else []
        self.mood = Mood(s.get("mood", "neutral"), num("level"), num("felt") or None)

    def save(self):
        now = time.time()
        conf.write(STATE, json.dumps({"first": self.first or now, "seen": now, "recent": self.lines.recent,
                                      "mood": self.mood.name, "level": self.mood.level, "felt": self.mood.when}))

    def line(self, category, fallback="speaking", **fill):
        casual = conf.load()["karasu"]["casual"]
        text, face = self.lines.pick(category, casual, fill)
        if category in FEELS:
            self.mood.feel(FEELS[category])
        return text, face or fallback

    def hello(self):
        """An opening line that fits the hour, the season and her mood."""
        roll = random.random()
        if roll < .02:
            return self.line("rare")
        if roll < .12 and season():
            return self.line(season())
        return self.line(part_of_day() if roll < .62 else "greeting")

    def menu(self, category=None):
        """The help menu: [(label, what to say)]"""
        if not category:
            return [(name, f"/{cid}") for cid, name in self.registry.categories]
        return [(c["title"], c["say"][0]) for c in self.registry.commands.values() if c["in"] == category and c.get("title")] + [("Back", "help")]

    def reply(self, said):
        """An answer, or None when this needs the notes or an AI."""
        low = said.lower()
        if CRISIS.search(low):
            return Reply(CARE, "crying", "care")
        if said.startswith("/"):
            name = dict(self.registry.categories).get(said[1:])
            return Reply(f"{name}. Pick one.", "speaking", "help", choices=self.menu(said[1:])) if name else None
        cid, sure = self.registry.find(said)
        if not cid or sure < .56:
            return None
        self.lost = 0
        return self.run(cid, low)

    def show(self, said):
        """Something friendly about a show they named"""
        words = " " + re.sub(r"\b(?:and|the|a)\b", " ", " ".join(re.sub(r"[^a-z0-9]+", " ", said.lower().replace("'", "")).split())) + " "
        words = " ".join(words.split())
        if len(words.split()) > 14 or re.match(r"(?:install|open|find|search|look|google|download|delete|play)\b", words):
            return None
        for name, s in self.shows.items():
            want = " ".join(re.sub(r"\b(?:and|the|a)\b", " ", name).split())
            if re.search(rf"\b{re.escape(want)}\b", words):
                self.mood.feel("excited")
                return Reply(s["say"], s["face"], "anime")
        return None

    def heard_answer(self, said):
        """They answered a question of hers. Without an AI she can't follow it, but she can be nice about it."""
        if time.time() - self.asked > 900 or len(said.split()) > 14 or said.strip().endswith("?"):
            return None
        if re.match(r"(?:how|what|why|where|when|who|which|can|could|would|do|does|is|are|will|should|help|fix|my)\b", said.strip().lower()):
            return None
        self.asked = 0
        text, face = self.line("answered")
        return Reply(text, face, "answered") if text else None

    def confused(self, said=""):
        self.lost += 1
        topic = re.sub(r"^(?:(?:what|who|where)(?:'?s| is| are| was| were)|tell me about|do you know(?: about)?|explain|what does|how does|define)\s+(?:an? |the )?", "", said.strip(" ?!."), flags=re.I)
        if topic and topic != said.strip(" ?!.") and len(topic.split()) <= 6:
            text, face = self.line("lostidea")
            return Reply(text, face, choices=[(f"Look up {topic[:30]}", f"look up {topic}")] + self.menu())
        text, face = self.line("confused" if self.lost < 2 else "confusedagain")
        return Reply(text, face, choices=self.menu())

    def run(self, cid, low=""):
        c, tell = self.registry.commands[cid], getattr(self, "do_" + cid, None)
        if tell:
            r = tell(low)
            r = r if isinstance(r, Reply) else Reply(r)
            r.command = cid
            return r
        if c.get("confirm"):
            return Reply(c["confirm"], "suspicious", cid, action=cid, ask=c["confirm"], choices=[("Yes, do it", "yes"), ("No", "no")])
        if cid in LAUNCH:
            return Reply(SPOKEN[cid] or self.line("terminal")[0] or "Terminal.", "speaking", cid, action=cid)
        text, face = self.line(cid)
        more = {"joke": [("Another one", "another joke")], "fact": [("Another one", "fun fact")], "bored": [("Teach me something", "teach me something"), ("Tell me a joke", "joke")],
                "whoareyou": [("What can you do?", "help")], "greeting": [("What can you do?", "help")], "sad": [("Distract me", "tell me something interesting")]}
        return Reply(text, face, cid, choices=more.get(cid, []))

    # Answers from real readings
    def do_help(self, _):
        text, face = self.line("help")
        return Reply(text, face, choices=[("Do something for me", "note abilities")] + self.menu())

    def do_time(self, _):
        n = datetime.datetime.now()
        late = " It's getting late, so don't stay up too long, okay?" if part_of_day() == "latenight" else ""
        return Reply(f"{n:%H:%M}.{late}", "sleepy" if late else "speaking")

    def do_date(self, _):
        return f"{datetime.datetime.now():%A, %d %B %Y}.".replace(" 0", " ")

    def do_battery(self, _):
        b = machine.battery()
        if not b:
            return "I don't see a battery here. That's normal on a desktop or in a virtual machine."
        if b[1] == "charging":
            return f"{b[0]}% and charging."
        if b[1] in ("full", "not charging"):
            return f"{b[0]}%, plugged in."
        low = b[0] < 20
        return Reply(f"{b[0]}%, running on battery." + (" Let's find the charger." if low else ""), "shocked" if low else "speaking")

    def do_ram_total(self, _):
        m = machine.memory()
        return f"{m[1] / 2**30:.1f} GB that the system can use." if m else "I can't read the memory size here."

    def do_ram_used(self, _):
        m = machine.memory()
        if not m:
            return "I can't read memory use here."
        top = ", ".join(f"{n} ({machine.size(b)})" for n, b in machine.biggest())
        return f"{m[0] / 2**30:.1f} of {m[1] / 2**30:.1f} GB, so {100 * m[0] // m[1]}%. Biggest: {top}."

    def do_storage(self, _):
        d = machine.disks() or ([("/", *machine.disk())] if machine.disk() else [])
        if not d:
            return "I can't read the disks here."
        say = [f"{'The system disk' if w == '/' else w.rsplit('/', 1)[-1]} has {machine.size(f)} free of {machine.size(t)}." for w, f, t in d[:4]]
        full = d[0][1] / d[0][2] < .12
        return Reply(" ".join(say) + (" That's getting tight. Shall we clear some?" if full else ""), "suspicious" if full else "speaking", choices=[("Free up space", "note space")])

    def do_processor(self, _):
        name, n = machine.processor()
        return f"{name}, {n} thread{'s' * (n != 1)}." if name else "I couldn't find its name, sorry."

    def do_graphics(self, _):
        g = machine.graphics()
        return (" and ".join(g) + ".").replace("a graphics", "A graphics", 1) if g else "I can't find a graphics chip I can name here."

    def do_system(self, _):
        kernel = " ".join((machine.text("/proc/sys/kernel/osrelease") or "").split())
        return f"{machine.system()}, built on Void Linux" + (f", kernel {kernel}." if kernel else ".")

    def do_uptime(self, _):
        u = machine.uptime()
        if not u:
            return "I lost track, sorry!"
        return f"{machine.spell(u)[0].upper() + machine.spell(u)[1:]}." + (" A restart would do it good." if u > 7 * 86400 else "")

    def do_info(self, _):
        m, d, (cpu, n) = machine.memory(), machine.disk(), machine.processor()
        rows = [("System", machine.system()), ("Computer", machine.model()), ("Processor", cpu and f"{cpu} ({n} threads)"),
                ("Graphics", ", ".join(machine.graphics() or []) or None), ("Memory", m and f"{m[1] / 2**30:.1f} GB"),
                ("Disk", d and f"{machine.size(d[0])} free of {machine.size(d[1])}")]
        note = "\nThis is a virtual machine, so some of that hardware is simulated." if machine.virtual() else ""
        return "\n".join(f"{a}: {b}" for a, b in rows if b) + note

    def do_heat(self, _):
        h = machine.heat()
        if h is None:
            return "There's no temperature sensor I can read here. Virtual machines usually hide them."
        return f"The hottest part is {h} °C. " + ("That's fine!" if h < 75 else "Warm, but okay." if h < 88 else "That's too hot! Put it on a hard surface so the fan can breathe.")

    def do_slow(self, _):
        why, m, d, h, cpu = [], machine.memory(), machine.disk(), machine.heat(), machine.cpu_use()
        if m and m[0] / m[1] > .85:
            why.append(f"memory is {100 * m[0] // m[1]}% full, and the biggest user is {machine.biggest(1)[0][0]}")
        if cpu > .85:
            why.append(f"the processor is {cpu * 100:.0f}% busy")
        if d and d[0] / d[1] < .08:
            why.append(f"the disk only has {machine.size(d[0])} free")
        if h and h > 88:
            why.append(f"it's running hot at {h} °C, so it slows itself down")
        u = machine.uptime() or 0
        if u > 10 * 86400:
            why.append(f"it hasn't been restarted for {int(u // 86400)} days")
        if not why:
            return Reply("Nothing looks wrong right now. Memory, disk and processor all have room. If it happens again, ask me while it's slow.", "relieved", choices=[("Task manager", "task manager")])
        said = why[0] if len(why) == 1 else ", ".join(why[:-1]) + " and " + why[-1]
        return Reply(f"I think I found it: {said}.", "thinking", choices=[("Task manager", "task manager")] + ([("Free up space", "note space")] if "disk only" in said else []))

    def do_online(self, _):
        n = machine.network()
        if not n:
            return Reply("No. There's no network connection right now.", "speaking", choices=[("Fix Wi-Fi", "wifi")])
        return f"You're connected to a network through {n}. I can't promise the wider internet is up, because I don't contact outside servers to check."

    def do_no_sound(self, _):
        cards = machine.sound_cards()
        if not cards:
            return "There's no sound card here for me to use." + (" This is a virtual machine, and its window doesn't pass sound through. On a real laptop there will be one." if machine.virtual() else " Linux hasn't recognized one, so this could be a missing driver.")
        return Reply(f"I can see a sound card: {cards[0]}. Check that it isn't muted: click the speaker in the taskbar.", "speaking", choices=[("Sound help", "sound volume help")])

    def do_learn(self, _):
        pages = sorted((conf.SHARE / "lessons").glob("*.md"))
        return Reply("Pick a lesson. Only use these on your own machines, or ones you have permission to test.", "speaking",
                     choices=[(p.read_text(encoding="utf-8").split("\n", 1)[0].split(": ", 1)[-1].split(" (")[0], f"learn {p.stem}") for p in pages])

    def do_notes(self, _):
        pages = sorted((conf.SHARE / "help").glob("*.md"))
        return Reply("Here are my notes!", "speaking", choices=[(p.stem.capitalize(), f"note {p.stem}") for p in pages])

    def do_size(self, low):
        way = "size-down" if re.search(r"small|shrink|too big", low) else "size-up" if re.search(r"big|grow|large|too small", low) else "size"
        return Reply({"size-down": "Tiny me! How's this?", "size-up": "Bigger! Now you can't miss me."}.get(way, SPOKEN["size"]), "giggling", action=way)

    def do_hide(self, _):
        return Reply(*self.line("bye_hide"), action="hide")

    def do_quiet(self, _):
        return Reply(*self.line("shutup"), action="quiet")

    def do_greeting(self, _):
        text, face = self.hello()
        return Reply(text, face, choices=[("What can you do?", "help")])

    def do_shutdown(self, _):
        c = self.registry.commands["shutdown"]
        return Reply(c["confirm"], "suspicious", action="shutdown", ask=c["confirm"], choices=[("Yes, do it", "yes"), ("No", "no")])
