"""What Karasu can do on this computer. Each tool does one thing, checks that it really happened, and says so.

Rules that hold for every tool:
- Programs are started from fixed argument lists. Nothing a person or an AI wrote is ever given to a shell.
- Files are only touched inside the home folder, never in hidden folders, and never overwritten. Deleting means the trash.
- A tool that can't confirm its result raises Trouble. One this computer can't do raises Unavailable.
- New tool: write a function with @tool. Its permission, settings switch and tests follow from that line.
"""
import ast, datetime, math, operator, os, re, select, shutil, signal, subprocess, time
from dataclasses import dataclass
from pathlib import Path

import conf, machine

GROUPS = {       # permission: (title, what it covers, on by default)
    "apps": ("Programs and windows", "Open and close programs, switch windows", True),
    "files": ("Files and folders", "Find, create, rename, move and sort files in your home folder", True),
    "controls": ("Sound, screen and network", "Volume, brightness, Wi-Fi, notifications", True),
    "reminders": ("Reminders and timers", "Remind you at the time you ask for", True),
    "software": ("Programs from Void Linux", "Check for updates, install and remove programs. Always asks first", True),
    "power": ("Sleep", "Put the computer to sleep. Always asks first", True),
    "code": ("Running code", "Build and run programs in a closed box with limits", False),
    "web": ("Looking things up online", "Weather, news, Wikipedia and pages you name. Sends what you ask to those sites", False),
    "screen": ("The window you're using", "See the title of the window in front, only when you ask", False),
}
TOOLS = {}
HOMEDIR = Path.home()


class Trouble(Exception):
    """It was tried and did not work"""


class Unavailable(Exception):
    """This computer can't do it, or something is missing"""


@dataclass
class Tool:
    name: str
    group: str
    title: str
    ask: bool           # needs a yes every time
    args: dict          # name: what it is, for the AI
    run: object


def tool(group, title, ask=False, **args):
    def add(fn):
        TOOLS[fn.__name__] = Tool(fn.__name__, group, title, ask, args, fn)
        return fn
    return add


class Job:
    """What a tool gets to work with: a way to run programs, report progress, and notice that it should stop."""

    def __init__(self, main=None, progress=None):
        self.main = main or (lambda f: f())     # runs something on the desktop's own thread
        self.progress, self.stopped, self.child, self.undo = progress or (lambda _t: None), False, None, []
        self.desktop = main is not None

    def stop(self):
        self.stopped = True
        c = self.child
        if c and c.poll() is None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(c.pid, sig)
                    c.wait(1)
                    break
                except (OSError, subprocess.TimeoutExpired):
                    continue

    def check(self):
        if self.stopped:
            raise Trouble("Stopped, as you asked.")

    def run(self, argv, timeout=30, stdin=None, cwd=None, limit=200_000):
        """(exit code, output). Runs at low priority, so it never gets in your way."""
        self.check()
        if not shutil.which(argv[0]):
            raise Unavailable(f"{argv[0]} isn't installed.")
        try:
            self.child = subprocess.Popen([str(a) for a in argv], stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          cwd=cwd, start_new_session=True, preexec_fn=lambda: os.nice(10), env=dict(os.environ, LC_ALL="C.UTF-8"))
            out = self.collect(stdin, timeout, limit)
        except OSError as e:
            raise Trouble(f"{argv[0]} wouldn't start: {e.strerror}.") from None
        self.check()
        return self.child.returncode, out.decode("utf-8", "replace")

    def collect(self, stdin, timeout, limit):
        """Read its output, with an end to both the time and the amount"""
        c, out, end = self.child, b"", time.monotonic() + timeout
        if stdin is not None:
            try:
                c.stdin.write(stdin.encode())
                c.stdin.close()
            except OSError:
                pass
        while True:
            left = end - time.monotonic()
            if left <= 0:
                self.stop_child()
                raise Trouble(f"It took longer than {timeout} seconds, so I stopped it.")
            if select.select([c.stdout], [], [], min(left, .5))[0]:
                bit = os.read(c.stdout.fileno(), 65536)
                if not bit:
                    break
                out += bit
                if len(out) > limit:
                    self.stop_child()
                    raise Trouble("It printed far too much, so I stopped it. The start was:\n" + out[:400].decode("utf-8", "replace"))
        try:
            c.wait(max(1, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            self.stop_child()
            raise Trouble(f"It took longer than {timeout} seconds, so I stopped it.") from None
        c.stdout.close()
        return out

    def stop_child(self):
        try:
            os.killpg(self.child.pid, signal.SIGKILL)
            self.child.wait(2)
        except (OSError, subprocess.TimeoutExpired):
            pass

    def launch(self, argv):
        """Start a program that keeps running"""
        self.check()
        if not shutil.which(argv[0]):
            raise Unavailable(f"{argv[0]} isn't installed.")
        p = subprocess.Popen([str(a) for a in argv], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        time.sleep(.7)
        if p.poll() not in (None, 0):
            raise Trouble("It started, but closed again right away.")


# ---- places and files ----
PLACES = {"desktop": "DESKTOP", "downloads": "DOWNLOAD", "download": "DOWNLOAD", "documents": "DOCUMENTS", "document": "DOCUMENTS", "pictures": "PICTURES", "picture": "PICTURES", "photos": "PICTURES",
          "images": "PICTURES", "music": "MUSIC", "videos": "VIDEOS", "movies": "VIDEOS", "home": "HOME"}
FALLBACK = {"DESKTOP": "Desktop", "DOWNLOAD": "Downloads", "DOCUMENTS": "Documents", "PICTURES": "Pictures", "MUSIC": "Music", "VIDEOS": "Videos", "HOME": ""}
KINDS = {"pdf": ("pdf",), "picture": ("jpg", "jpeg", "png", "gif", "webp", "heic", "bmp", "tif", "tiff"), "video": ("mp4", "mkv", "webm", "avi", "mov"), "song": ("mp3", "flac", "ogg", "opus", "wav", "m4a"),
         "document": ("odt", "doc", "docx", "txt", "md", "rtf", "pdf"), "archive": ("zip", "7z", "rar", "gz", "xz", "tar", "zst", "tgz"), "spreadsheet": ("ods", "xls", "xlsx", "csv")}
KINDS.update({"photo": KINDS["picture"], "image": KINDS["picture"], "movie": KINDS["video"], "music": KINDS["song"], "zip": KINDS["archive"], "text file": ("txt", "md"), "file": ()})


def place(name):
    key = PLACES.get(name.strip().lower().removeprefix("my ").removesuffix(" folder"))
    if not key:
        return None
    m = re.search(rf'^XDG_{key}_DIR="\$HOME/?([^"]*)"', (machine.text(conf.HOME / "user-dirs.dirs") or ""), re.M)
    return HOMEDIR / (m[1] if m else FALLBACK[key])


def inside(path, new=False):
    """A path in the home folder that isn't hidden. Links that lead out of it are refused."""
    p = Path(os.path.expanduser(str(path)))
    p = p if p.is_absolute() else HOMEDIR / p
    real, base = (p.parent.resolve() / p.name if new else p.resolve()), HOMEDIR.resolve()
    if real != base and base not in real.parents:
        raise Trouble("I only work inside your home folder.")
    if any(part.startswith(".") for part in real.relative_to(base).parts):
        raise Trouble("I stay out of hidden folders. That's where settings and keys live.")
    return real


def clean_name(name):
    name = " ".join(str(name).replace("/", "-").replace("\0", "").split()).strip(" .\"'")
    if not name or len(name.encode()) > 200:
        raise Trouble("That name won't work for a file.")
    return name


def free_name(p):
    """The same name with a number, if it is taken. Nothing is ever overwritten."""
    n, q = 2, p
    while q.exists() or q.is_symlink():
        q = p.with_name(f"{p.stem} ({n}){p.suffix}" if not p.is_dir() else f"{p.name} ({n})")
        n += 1
    return q


def nice(p):
    p = Path(p)
    try:
        r = p.relative_to(HOMEDIR.resolve())
    except ValueError:
        try:
            r = p.relative_to(HOMEDIR)
        except ValueError:
            return str(p)
    return str(r) if str(r) != "." else "your home folder"


def walk(root, job, most=60_000):
    seen, end = 0, time.monotonic() + 20
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("node_modules", "__pycache__")]
        for f in files:
            if not f.startswith("."):
                seen += 1
                if seen > most or time.monotonic() > end:
                    return
                yield Path(d, f)
        job.check()


def look_for(job, name="", kind="", where=None, since=None, until=None):
    ext, words = KINDS.get(kind, ()), [w for w in re.split(r"[\s_-]+", name.lower()) if w]
    out = []
    for f in walk(where or HOMEDIR, job):
        low = f.name.lower()
        if ext and f.suffix.lower().lstrip(".") not in ext or not all(w in low for w in words):
            continue
        try:
            t = f.stat()
        except OSError:
            continue
        if since and t.st_mtime < since or until and t.st_mtime >= until:
            continue
        out.append((t.st_mtime, t.st_size, f))
    return sorted(out, reverse=True)


def one_file(job, name, where=None):
    p = Path(os.path.expanduser(name))
    if ("/" in name) and p.exists():
        return inside(p)
    base = place(where) if where else None
    for root in filter(None, (base, HOMEDIR, *(place(x) for x in ("desktop", "downloads", "documents", "pictures")))):
        if (root / name).exists() and name.strip("."):
            return inside(root / name)
    hits = look_for(job, name, where=base)
    if not hits:
        raise Trouble(f"I couldn't find anything called {name}.")
    if len(hits) > 1 and hits[0][2].stem.lower() != name.lower():
        raise Trouble(f"There are {len(hits)} files like that. Which one? " + ", ".join(nice(h[2]) for h in hits[:4]))
    return inside(hits[0][2])


@tool("files", "Create a folder", name="name of the folder", where="desktop, downloads, documents, pictures, music, videos or home")
def make_folder(job, name, where="home"):
    p = free_name(inside((place(where) or inside(where)) / clean_name(name), True))
    p.mkdir(parents=True)
    if not p.is_dir():
        raise Trouble("The folder didn't appear.")
    job.undo.append(("rmdir", str(p)))
    return f"I made the folder {nice(p)}."


@tool("files", "Write a text file", name="file name", text="what goes in it", where="folder")
def write_note(job, name, text="", where="documents"):
    name = clean_name(name)
    p = free_name(inside((place(where) or inside(where)) / (name if "." in name else name + ".txt"), True))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.rstrip() + "\n" if text else "", encoding="utf-8")
    if not p.is_file():
        raise Trouble("The file didn't appear.")
    job.undo.append(("trash", str(p)))
    return f"I saved it as {nice(p)}."


@tool("files", "Find files", name="words in the name", kind="pdf, picture, video, song, document, archive, spreadsheet or file", where="folder", when="today, yesterday, this week, or empty")
def find_files(job, name="", kind="", where="", when=""):
    mid = datetime.datetime.combine(datetime.date.today(), datetime.time()).timestamp()
    since, until = {"today": (mid, None), "yesterday": (mid - 86400, mid), "this week": (mid - 6 * 86400, None)}.get(when, (None, None))
    hits = look_for(job, name, kind, place(where) if where else None, since, until)
    if not hits:
        raise Trouble("I looked, but nothing matches that.")
    job.found = [str(h[2]) for h in hits[:8]]
    more = f"\n...and {len(hits) - 8} more" if len(hits) > 8 else ""
    return (f"I found {len(hits)}, newest first:" if len(hits) > 1 else "Found it:") + "\n" + "\n".join(f"{nice(f)}  ({machine.size(s)})" for _, s, f in hits[:8]) + more


@tool("files", "Find the largest files", where="folder")
def largest_files(job, where="home"):
    hits = sorted(look_for(job, where=place(where) or inside(where)), key=lambda h: -h[1])[:8]
    if not hits:
        raise Trouble("There are no files in there.")
    return "The biggest ones:\n" + "\n".join(f"{machine.size(s)}  {nice(f)}" for _, s, f in hits)


@tool("files", "Rename a file or folder", name="current name", new="new name")
def rename(job, name, new):
    p = one_file(job, name)
    new = clean_name(new)
    q = p.with_name(new if p.is_dir() or "." in new else new + p.suffix)
    if q.exists():
        raise Trouble(f"There's already something called {q.name} there.")
    inside(q, True)
    p.rename(q)
    if p.exists() or not q.exists():
        raise Trouble("The name didn't change.")
    job.undo.append(("move", str(q), str(p)))
    return f"{p.name} is now called {q.name}."


@tool("files", "Move a file or folder", name="file name", to="folder")
def move(job, name, to):
    p, d = one_file(job, name), place(to) or inside(to)
    if not d.is_dir():
        found = [x for x in (HOMEDIR, place("desktop"), place("documents")) if (x / to).is_dir()]
        if not found:
            raise Trouble(f"I don't see a folder called {to}.")
        d = inside(found[0] / to)
    if d == p or p in d.parents:
        raise Trouble("A folder can't go inside itself.")
    q = free_name(d / p.name)
    shutil.move(str(p), str(q))
    if p.exists() or not q.exists():
        raise Trouble("It didn't arrive where it should.")
    job.undo.append(("move", str(q), str(p)))
    return f"I moved {p.name} to {nice(d)}."


@tool("files", "Move a file to the trash", ask=True, name="file name")
def trash(job, name):
    p = one_file(job, name)
    if p in (HOMEDIR.resolve(), *(place(x) for x in PLACES)):
        raise Trouble("That's one of your main folders. I won't throw it away.")
    code, out = job.run(["gio", "trash", "--", p])
    if code or p.exists():
        raise Trouble(f"It's still there. {out.strip()[:120]}")
    return f"{p.name} is in the trash. You can still get it back from there."


SORT = {"Pictures": KINDS["picture"], "Videos": KINDS["video"], "Music": KINDS["song"], "Documents": KINDS["document"] + KINDS["spreadsheet"], "Archives": KINDS["archive"]}


def sorting(job, where, by):
    """[(from, to)] for the files directly inside a folder"""
    d = place(where) or inside(where)
    out = []
    for f in sorted(d.iterdir()) if d.is_dir() else []:
        if f.name.startswith(".") or not f.is_file() or f.is_symlink() or f.suffix in (".part", ".crdownload"):
            continue
        ext = f.suffix.lower().lstrip(".")
        if by == "date":
            if where in ("pictures", "photos", "images", "picture") and ext not in KINDS["picture"] + KINDS["video"]:
                continue
            t = datetime.date.fromtimestamp(f.stat().st_mtime)
            out.append((f, d / f"{t:%Y}" / f"{t:%m %B}"))
        else:
            out.append((f, d / next((k for k, v in SORT.items() if ext in v), "Other")))
    return out


@tool("files", "Sort files into folders", ask=True, where="folder", by="date or kind")
def organize(job, where="downloads", by="kind"):
    todo = sorting(job, where, by)
    if not todo:
        raise Trouble("There's nothing loose in there to sort.")
    done = 0
    for f, d in todo:
        job.check()
        d.mkdir(parents=True, exist_ok=True)
        q = free_name(d / f.name)
        f.rename(q)
        job.undo.append(("move", str(q), str(f)))
        done += q.exists() and not f.exists()
        job.progress(f"{done} of {len(todo)}")
    if done != len(todo):
        raise Trouble(f"Only {done} of {len(todo)} files moved.")
    return f"I sorted {done} file{'s' * (done != 1)} into {len({d for _, d in todo})} folder{'s' * (len({d for _, d in todo}) != 1)}. Say \"undo that\" if you want it back."


@tool("files", "Open a file", name="file name")
def open_file(job, name):
    p = one_file(job, name)
    code, out = job.run(["gio", "open", p], 15)
    if code:
        raise Trouble(f"Nothing here can open it. {out.strip()[:120]}")
    return f"I opened {p.name}."


def undo(job, steps):
    """Put files back, last change first. Never overwrites and never deletes for good."""
    n = 0
    for kind, a, *b in reversed(steps):
        a = Path(a)
        if kind == "move" and a.exists() and not Path(b[0]).exists():
            Path(b[0]).parent.mkdir(parents=True, exist_ok=True)
            a.rename(b[0])
            n += 1
            for d in (a.parent, a.parent.parent):
                if d != HOMEDIR and d not in {place(x) for x in PLACES} and d.is_dir() and not any(d.iterdir()):
                    d.rmdir()
        elif kind == "rmdir" and a.is_dir() and not any(a.iterdir()):
            a.rmdir()
            n += 1
        elif kind == "trash" and a.exists():
            n += job.run(["gio", "trash", "--", a])[0] == 0
    if not n:
        raise Trouble("There was nothing left to put back.")
    return "Done, everything is back where it was." if n == len(steps) else f"I put back {n} of {len(steps)}. The others had already changed."


# ---- programs and windows ----
def programs():
    """{name in lower case: (name, desktop id)}"""
    out = {}
    for d in (Path("/usr/share/applications"), HOMEDIR / ".local/share/applications"):
        for f in sorted(d.glob("*.desktop")):
            t = (machine.text(f) or "").split("\n[Desktop Action", 1)[0]
            get = lambda k: (re.search(rf"^{k}=(.*)$", t, re.M) or [None, ""])[1].strip()
            if get("Type") == "Application" and get("NoDisplay").lower() != "true" and get("Name"):
                out[get("Name").lower()] = (get("Name"), f.stem)
                out.setdefault(f.stem.lower().split(".")[-1], (get("Name"), f.stem))
                if get("GenericName"):
                    out.setdefault(get("GenericName").lower(), (get("Name"), f.stem))
    return out


def program(name):
    name, all_ = name.strip().lower(), programs()
    also = {"browser": "web browser", "files": "thunar", "terminal": "xfce4-terminal", "text editor": "geany", "editor": "geany", "settings": "karasuos settings"}
    for n in (name, also.get(name, ""), name.replace(" ", "-"), name.replace(" ", "")):
        if n in all_:
            return all_[n]
    near = sorted({v for k, v in all_.items() if len(name) > 2 and re.search(rf"\b{re.escape(name)}", k)}, key=lambda v: len(v[0]))
    return near[0] if near else None


@tool("apps", "Open a program", name="program name")
def open_app(job, name):
    p = program(name)
    if not p:
        raise Unavailable(f"{name} isn't installed here. I can look for it: \"install {name}\".")
    code, out = job.run(["gtk-launch", p[1]], 15)
    if code:
        raise Trouble(f"{p[0]} wouldn't start. {out.strip()[:120]}")
    return f"{p[0]} is opening."


@tool("apps", "Search the web in the browser", query="what to search for")
def browser_search(job, query):
    from urllib.parse import quote_plus
    b = next((x for x in ("firefox", "firefox-esr", "chromium", "falkon", "epiphany") if shutil.which(x)), None)
    if not b:
        raise Unavailable("There's no web browser yet. Choose Web Browser in the menu and it gets Firefox for you.")
    job.launch([b, "https://duckduckgo.com/?q=" + quote_plus(query)])
    return f"I opened a search for {query}."


@tool("apps", "Open a website", address="web address")
def open_site(job, address):
    u = address if "://" in address else "https://" + address
    if not re.fullmatch(r"https?://[\w.-]+\.[a-z]{2,}(:\d+)?(/[^\s]*)?", u, re.I):
        raise Trouble("That doesn't look like a web address.")
    b = next((x for x in ("firefox", "firefox-esr", "chromium", "falkon", "epiphany") if shutil.which(x)), None)
    if not b:
        raise Unavailable("There's no web browser yet. Choose Web Browser in the menu and it gets Firefox for you.")
    job.launch([b, u])
    return f"Opening {u.split('://')[1].split('/')[0]}."


def windows():
    import gi
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck
    s = Wnck.Screen.get_default()
    s.force_update()
    return s, [w for w in s.get_windows() if not w.is_skip_tasklist()]


def on_desktop(job):
    if not job.desktop:
        raise Unavailable("That one needs the desktop. Click me there and ask again.")


def window(name):
    s, ws = windows()
    low = name.lower()
    hit = [w for w in ws if low in w.get_name().lower() or low in (w.get_class_group_name() or "").lower()]
    if not hit and program(name):
        real = program(name)
        hit = [w for w in ws if real[1].lower().split(".")[-1] in (w.get_class_group_name() or "").lower() or real[0].lower() in w.get_name().lower()]
    return s, hit


@tool("apps", "Switch to a window", name="program or window title")
def switch_window(job, name):
    on_desktop(job)
    def go():
        s, hit = window(name)
        if hit:
            hit[0].activate(int(time.time()))
        return hit and hit[0].get_xid()
    x = job.main(go)
    if not x:
        raise Trouble(f"I don't see an open window for {name}.")
    time.sleep(.5)
    if job.main(lambda: (lambda w: w and w.get_xid())(windows()[0].get_active_window())) != x:
        raise Trouble("I asked for it, but it didn't come to the front.")
    return "There it is."


@tool("apps", "Close a program", name="program or window title")
def close_app(job, name):
    on_desktop(job)
    def go():
        _, hit = window(name)
        for w in hit:
            w.close(int(time.time()))
        return [w.get_xid() for w in hit]
    ids = job.main(go)
    if not ids:
        raise Trouble(f"I don't see an open window for {name}.")
    for _ in range(12):
        time.sleep(.25)
        left = job.main(lambda: [w for w in windows()[1] if w.get_xid() in ids])
        if not left:
            return "Closed." if len(ids) == 1 else f"Closed all {len(ids)} windows."
    raise Trouble("I asked it to close, but it's still open. It may be asking you to save something.")


@tool("apps", "List open windows")
def list_windows(job):
    on_desktop(job)
    names = job.main(lambda: [w.get_name() for w in windows()[1]])
    return "Open right now:\n" + "\n".join(names) if names else "Nothing is open right now."


@tool("screen", "See which window is in front")
def active_window(job):
    on_desktop(job)
    name = job.main(lambda: (lambda w: w and (w.get_name(), w.get_class_group_name()))(windows()[0].get_active_window()))
    if not name:
        raise Trouble("No window is in front right now.")
    return f"The window in front is \"{name[0]}\" ({name[1]})."


@tool("apps", "Find what uses the most power and memory")
def busiest(job):
    a = {}
    def times():
        out = {}
        for p in Path("/proc").glob("[0-9]*/stat"):
            t = machine.text(p) or ""
            if ")" in t:
                f = t.rsplit(")", 1)[1].split()
                out[p.parent.name] = (t[t.index("(") + 1:t.rindex(")")], int(f[11]) + int(f[12]))
        return out
    a = times()
    time.sleep(1)
    use = {}
    hz = os.sysconf("SC_CLK_TCK")
    for pid, (n, t) in times().items():
        if pid in a:
            use[n] = use.get(n, 0) + (t - a[pid][1]) / hz * 100
    top = [(n, u) for n, u in sorted(use.items(), key=lambda x: -x[1])[:3] if u >= 1]
    return "Processor: " + (", ".join(f"{n} {u:.0f}%" for n, u in top) or "nearly idle") + ".\nMemory: " + ", ".join(f"{n} {machine.size(b)}" for n, b in machine.biggest(4)) + "."


# ---- controls ----
@tool("controls", "Change the volume", level="0 to 100, or up, down, mute, unmute")
def volume(job, level):
    s, level = "@DEFAULT_AUDIO_SINK@", str(level).strip("% ").lower()
    read = lambda: job.run(["wpctl", "get-volume", s], 5)[1]
    before = re.search(r"([\d.]+)", read())
    if not before:
        raise Unavailable("I can't find a sound output on this computer.")
    if level in ("mute", "unmute"):
        job.run(["wpctl", "set-mute", s, "1" if level == "mute" else "0"], 5)
        if ("MUTED" in read()) != (level == "mute"):
            raise Trouble("The sound didn't change.")
        return "Muted." if level == "mute" else "Sound is back on."
    want = float(before[1]) * 100 + 10 if level == "up" else float(before[1]) * 100 - 10 if level == "down" else float(level)
    want = round(min(100, max(0, want)))
    job.run(["wpctl", "set-volume", s, f"{want}%"], 5)
    now = re.search(r"([\d.]+)", read())
    if not now or abs(float(now[1]) * 100 - want) > 2:
        raise Trouble("The volume didn't change.")
    return f"Volume is at {want}%."


@tool("controls", "Change the brightness", level="5 to 100, or up, down")
def brightness(job, level):
    d = next(iter(sorted(Path("/sys/class/backlight").glob("*"))), None)
    if not d:
        raise Unavailable("This screen's brightness can't be changed from here.")
    top, now, level = int(machine.text(d / "max_brightness")), int(machine.text(d / "brightness")), str(level).strip("% ").lower()
    want = now * 100 / top + 15 if level == "up" else now * 100 / top - 15 if level == "down" else float(level)
    want = min(100, max(5, want))
    job.run(["gdbus", "call", "--system", "--dest", "org.freedesktop.login1", "--object-path", "/org/freedesktop/login1/session/auto", "--method", "org.freedesktop.login1.Session.SetBrightness",
             "backlight", d.name, str(round(top * want / 100))], 5)
    if abs(int(machine.text(d / "brightness")) * 100 / top - want) > 3:
        raise Trouble("The brightness didn't change.")
    return f"Brightness is at {want:.0f}%."


@tool("controls", "Turn Wi-Fi on or off", on="on or off")
def wifi(job, on="on"):
    job.run(["nmcli", "radio", "wifi", "on" if on == "on" else "off"], 10)
    time.sleep(.5)
    if (job.run(["nmcli", "radio", "wifi"], 5)[1].strip() == "enabled") != (on == "on"):
        raise Trouble("Wi-Fi didn't change.")
    return f"Wi-Fi is {on}."


@tool("controls", "List Wi-Fi networks nearby")
def wifi_list(job):
    code, out = job.run(["nmcli", "-t", "-f", "SIGNAL,SSID", "device", "wifi", "list"], 20)
    seen = {}
    for l in out.splitlines():
        a, _, n = l.partition(":")
        if a.isdigit() and n:
            seen[n] = max(int(a), seen.get(n, 0))
    if code or not seen:
        raise Trouble("I can't see any networks right now.")
    return "Networks nearby:\n" + "\n".join(f"{n}  ({s}%)" for n, s in sorted(seen.items(), key=lambda x: -x[1])[:8]) + "\nClick the network icon to join one."


@tool("controls", "Turn Bluetooth on or off", on="on or off")
def bluetooth(job, on="on"):
    if not shutil.which("bluetoothctl"):
        raise Unavailable("Bluetooth support isn't installed. It's the package bluez.")
    job.run(["bluetoothctl", "power", on], 8)
    if ("Powered: yes" in job.run(["bluetoothctl", "show"], 5)[1]) != (on == "on"):
        raise Trouble("Bluetooth didn't change.")
    return f"Bluetooth is {on}."


@tool("controls", "Turn notifications on or off", on="on or off")
def notifications(job, on="on"):
    q = ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"]
    job.run(q + ["-n", "-t", "bool", "-s", "false" if on == "on" else "true"], 5)
    if job.run(q, 5)[1].strip() != ("false" if on == "on" else "true"):
        raise Trouble("That setting didn't change.")
    return "Notifications are back on." if on == "on" else "Do not disturb is on. I'll keep it quiet."


@tool("controls", "List connected devices")
def devices(job):
    names = {n for p in Path("/sys/bus/usb/devices").glob("*/product") if (n := machine.text(p)) and "Host Controller" not in n}
    drives = [f"{w.rsplit('/', 1)[-1]} ({machine.size(t)} drive)" for w, _, t in machine.disks() if w.startswith(("/run/media", "/media", "/mnt"))]
    return "Connected:\n" + "\n".join(sorted(names) + drives) if names or drives else "I don't see any USB devices."


@tool("power", "Put the computer to sleep", ask=True)
def suspend(job):
    if job.run(["loginctl", "suspend"], 10)[0]:
        raise Trouble("The computer wouldn't go to sleep.")
    return "Sleep well. See you soon!"


# ---- software ----
PACKAGE = re.compile(r"[a-z0-9][a-z0-9.+_-]{0,60}", re.I)
SUGGEST = {"video editor": ("shotcut", "Shotcut"), "photo editor": ("gimp", "GIMP"), "image editor": ("gimp", "GIMP"), "drawing": ("krita", "Krita"), "paint": ("mtpaint", "mtPaint"), "office": ("libreoffice", "LibreOffice"),
           "word processor": ("abiword", "AbiWord"), "spreadsheet": ("gnumeric", "Gnumeric"), "music player": ("audacious", "Audacious"), "video player": ("mpv", "mpv"), "pdf reader": ("zathura-pdf-mupdf", "Zathura"),
           "pdf viewer": ("zathura-pdf-mupdf", "Zathura"), "password manager": ("keepassxc", "KeePassXC"), "browser": ("firefox", "Firefox"), "audio editor": ("audacity", "Audacity"), "email": ("claws-mail", "Claws Mail")}


def installed(job, pkg):
    return job.run(["xbps-query", pkg], 10)[0] == 0


def find_package(job, words):
    """(package, description) for a name or a description like 'video editor'"""
    low = re.sub(r"\b(a|an|the|some|lightweight|light|simple|small|good|free|program|app|for me|please)\b", " ", words.lower())
    low = " ".join(low.split())
    kind = next((k for k in SUGGEST if k in low), None)
    guess = SUGGEST[kind][0] if kind else low.replace(" ", "-")
    if PACKAGE.fullmatch(guess):
        code, out = job.run(["xbps-query", "-R", "-p", "short_desc", guess], 40)
        if code == 0 and out.strip():
            return guess, out.strip()
    code, out = job.run(["xbps-query", "-Rs", low], 40)
    hits = [m.groups() for m in re.finditer(r"^\[.\] (\S+)-[^-\s]+\s+(.*)$", out, re.M)]
    hits.sort(key=lambda h: (low.replace(" ", "-") not in h[0], len(h[0])))
    if not hits:
        raise Trouble(f"Void doesn't have anything for {words}, or the network is off.")
    return hits[0]


def as_admin(job, argv, wait):
    """The system's own password window. Karasu never sees the password."""
    if not shutil.which("pkexec"):
        raise Unavailable("The system's password window (polkit) is missing.")
    code, out = job.run(["pkexec", *argv], wait)
    if code in (126, 127):
        raise Trouble("You closed the password window, so nothing was changed.")
    return code, out


@tool("software", "Check for updates")
def check_updates(job):
    code, out = job.run(["xbps-install", "-Mun"], 120)
    if code and not out.strip():
        raise Trouble("I couldn't check. Is the network on?")
    names = [l.split()[0] for l in out.splitlines() if len(l.split()) >= 3 and l.split()[1] in ("update", "install")]
    if code and not names:
        raise Trouble("I couldn't check. " + out.strip().splitlines()[-1][:140])
    return "Everything is up to date!" if not names else f"There {'is 1 update' if len(names) == 1 else f'are {len(names)} updates'} waiting. Run karasu-update in a terminal when it suits you."


@tool("software", "Install a program", ask=True, package="package name or what it should do")
def install(job, package):
    pkg, about = find_package(job, package)
    if installed(job, pkg):
        return f"{pkg} is already installed."
    job.progress(f"Installing {pkg}")
    code, out = as_admin(job, ["/usr/bin/xbps-install", "-Sy", pkg], 1800)
    if code or not installed(job, pkg):
        last = (out.strip().splitlines() or [""])[-1][:160]
        raise Trouble(f"{pkg} didn't install. {last}" + (" Run karasu-update first, then try again." if "shlib" in out or "broken" in out else ""))
    return f"{pkg} is installed: {about}."


KEEP = re.compile(r"base-.*|linux.*|glibc.*|runit.*|xbps.*|grub.*|dracut.*|lightdm.*|xfce4?.*|xf.*|NetworkManager.*|network-manager.*|polkit.*|elogind.*|dbus.*|python3.*|gtk.*|nftables|apparmor|sudo|bash|coreutils|pipewire.*|wireplumber.*|mesa.*|xorg.*|void-.*")


@tool("software", "Remove a program", ask=True, package="package name")
def uninstall(job, package):
    pkg = package.strip().lower().replace(" ", "-")
    if not PACKAGE.fullmatch(pkg) or not installed(job, pkg):
        raise Trouble(f"{package} isn't installed, as far as I can see.")
    if KEEP.fullmatch(pkg):
        raise Trouble(f"{pkg} is part of what keeps this computer running, so I won't remove it.")
    code, out = as_admin(job, ["/usr/bin/xbps-remove", "-y", pkg], 300)
    if code or installed(job, pkg):
        raise Trouble(f"{pkg} is still there. {(out.strip().splitlines() or [''])[-1][:160]}")
    return f"{pkg} is removed."


# ---- numbers ----
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
UNITS = {"length": {"mm": .001, "cm": .01, "m": 1, "km": 1000, "inch": .0254, "in": .0254, "ft": .3048, "foot": .3048, "yard": .9144, "mile": 1609.344}, "weight": {"mg": 1e-6, "g": .001, "kg": 1, "oz": .028349523, "lb": .45359237, "pound": .45359237, "ton": 1000},
         "volume": {"ml": .001, "cl": .01, "l": 1, "liter": 1, "litre": 1, "cup": .2365882, "pint": .4731765, "gallon": 3.7854118, "tbsp": .0147868, "tsp": .0049289}, "data": {"b": 1, "byte": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024, "mib": 1024**2, "gib": 1024**3},
         "time": {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800}, "speed": {"kmh": 1, "km/h": 1, "mph": 1.609344, "m/s": 3.6}}


def calculate(text):
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*of\s*", r"(\1/100)*", text.lower().replace(",", ""))
    t = re.sub(r"\btimes\b|\bx\b|×", "*", t).replace("divided by", "/").replace("÷", "/").replace("plus", "+").replace("minus", "-").replace("^", "**").replace("squared", "**2")
    t = re.sub(r"(?:the )?(?:square root of|sqrt)\s*\(?\s*([\d.]+)\s*\)?", r"(\1**0.5)", t).strip(" ?=.")
    if not re.fullmatch(r"[\d\s.+*/()%-]+", t) or not re.search(r"\d\s*[-+*/%(]", t):
        return None
    def go(n, depth=0):
        if depth > 40:
            raise ValueError
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](go(n.operand, depth + 1))
        if isinstance(n, ast.BinOp):
            a, b = go(n.left, depth + 1), go(n.right, depth + 1)
            if isinstance(n.op, ast.Pow):
                if abs(b) > 200 or abs(a) > 1e6:
                    raise ValueError
                return a ** b
            return OPS[type(n.op)](a, b)
        raise ValueError
    try:
        v = go(ast.parse(t, mode="eval").body)
        return None if isinstance(v, complex) or not math.isfinite(v) else f"{v:,.10g}" if abs(v) < 1e15 else f"{v:.6g}"
    except ZeroDivisionError:
        return "nothing sensible, because you can't divide by zero"
    except (ValueError, SyntaxError, KeyError, OverflowError, RecursionError):
        return None


def convert(n, a, b):
    a, b = (re.sub(r"(?<=[a-z]{3})s$", "", re.sub(r"^(feet)$", "ft", re.sub(r"^inches$", "inch", x.lower().strip(" °")))) for x in (a, b))
    a, b = ({"kilometer": "km", "kilometre": "km", "meter": "m", "metre": "m", "centimeter": "cm", "kilogram": "kg", "gram": "g", "ounce": "oz", "lbs": "lb", "celsiu": "c", "celsius": "c", "fahrenheit": "f"}.get(x, x) for x in (a, b))
    if {a, b} == {"c", "f"}:
        return f"{n * 9 / 5 + 32 if a == 'c' else (n - 32) * 5 / 9:.1f} °{b.upper()}"
    for u in UNITS.values():
        if a in u and b in u:
            return f"{n * u[a] / u[b]:,.6g} {b}"
    return None


def advice():
    """Which AI models would fit in this computer's memory?"""
    m = machine.memory()
    gb = m[1] / 2**30 if m else 0
    if gb < 6:
        return f"This computer has {gb:.1f} GB of memory. A model that fits would be tiny and would push your programs out, so I don't recommend running one here. Let a stronger computer at home do it: karasu setup."
    size = "about 2 to 4 GB, such as a 3 to 4 billion parameter model at 4 bits" if gb < 12 else "about 5 GB, such as a 7 to 8 billion parameter model at 4 bits"
    return f"This computer has {gb:.1f} GB of memory, so a model of {size} could run here. Install a program that offers an OpenAI-style address on 127.0.0.1, then enter that address in karasu setup."


def preview(job, name, args):
    """(arguments, question) for a tool that asks first: what exactly would happen, looked up before the question"""
    if name == "install":
        pkg, about = find_package(job, args["package"])
        return dict(args, package=pkg), f"Install {pkg}? It's described as: {about}. The system will ask for your password."
    if name == "uninstall":
        return args, f"Remove {args['package']} from this computer? The system will ask for your password."
    if name == "trash":
        p = one_file(job, args["name"])
        return dict(args, name=str(p)), f"Move {nice(p)} to the trash?"
    if name == "organize":
        todo = sorting(job, args.get("where", "downloads"), args.get("by", "kind"))
        if not todo:
            raise Trouble("There's nothing loose in there to sort.")
        to = sorted({nice(d) for _, d in todo})
        return args, f"Sort {len(todo)} file{'s' * (len(todo) != 1)} into {', '.join(to[:5])}{' and more' if len(to) > 5 else ''}? You can undo it afterwards."
    if name == "suspend":
        return args, "Put the computer to sleep now?"
    return args, ""
