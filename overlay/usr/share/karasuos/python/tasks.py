"""Her to-do list: what she is doing, what waits for a yes, what happened, and a stop that always works.

A task is a list of steps. They run one after another in the background and stop at the first one that fails.
Every step ends as done, failed, stopped or unavailable, and only a checked result counts as done.
"""
import datetime, json, os, threading, time
from pathlib import Path

import conf, machine, tools
import coding, web  # noqa: F401  (they add their tools)

HISTORY = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "karasuos/tasks.json"
KEEP = 100


class Task:
    def __init__(self, title, steps):
        self.title, self.steps, self.state, self.when = title, [dict(tool=t, args=a, state="waiting", said="") for t, a in steps], "waiting", time.time()
        self.job, self.undo, self.progress = None, [], ""

    def needs_yes(self, always=False):
        return always or any(tools.TOOLS[s["tool"]].ask for s in self.steps)

    def blocked(self):
        """Titles of permissions that are switched off"""
        allow = conf.load()["allow"]
        return sorted({tools.GROUPS[tools.TOOLS[s["tool"]].group][0] for s in self.steps if not allow.get(tools.TOOLS[s["tool"]].group)})

    def result(self):
        return "\n".join(s["said"] for s in self.steps if s["said"])

    def plain(self):
        return {"title": self.title, "state": self.state, "when": self.when, "undo": self.undo,
                "steps": [{"tool": s["tool"], "state": s["state"], "said": s["said"][:600]} for s in self.steps]}


def check(steps):
    """Only known tools with the arguments they expect. Plans written by an AI pass through here too."""
    out = []
    for name, args in steps:
        t = tools.TOOLS.get(name)
        if not t or not isinstance(args, dict):
            raise tools.Trouble("I don't know how to do that yet.")
        out.append((name, {k: str(v)[:60_000 if k == "text" else 400] for k, v in args.items() if k in t.args and v is not None}))
    if not 0 < len(out) <= 12:
        raise tools.Trouble("That's too many steps at once. Let's do it in parts.")
    return out


class Runner:
    """Runs one task at a time. main runs a function on the desktop's thread, changed is called when something moves on."""

    def __init__(self, main=None, changed=None):
        self.main, self.changed, self.now, self.lock = main, changed or (lambda _t: None), None, threading.Lock()
        try:
            self.past = [t for t in json.loads(HISTORY.read_text(encoding="utf-8")) if isinstance(t, dict)][-KEEP:]
        except (OSError, ValueError, TypeError):
            self.past = []

    def busy(self):
        return self.now is not None

    def start(self, task, done=None):
        with self.lock:
            if self.now:
                raise tools.Trouble("I'm still working on something. You can stop it first.")
            off = task.blocked()
            if off:
                raise tools.Trouble(f"I'm not allowed to do that yet. It needs: {', '.join(off)}.")
            self.now = task
        threading.Thread(target=self.work, args=(task, done), daemon=True).start()

    def run(self, task):
        """The same, but waits for the end"""
        end = threading.Event()
        self.start(task, lambda _t: end.set())
        end.wait()
        return task

    def work(self, task, done):
        job = task.job = tools.Job(self.main, lambda text: (setattr(task, "progress", text), self.changed(task)))
        lim = conf.load()["limits"]
        watch = threading.Timer(lim["task_minutes"] * 60, job.stop)
        watch.daemon = True
        watch.start()
        task.state = "running"
        for s in task.steps:
            if task.state != "running":
                s["state"] = "skipped"
                continue
            s["state"], task.progress = "running", ""
            self.changed(task)
            t = tools.TOOLS[s["tool"]]
            try:
                m = machine.memory()
                if t.group == "code" and m and (m[1] - m[0]) / 2**20 < lim["low_memory"]:
                    raise tools.Trouble("Memory is nearly full, so I'm holding off. Close something and ask me again.")
                job.check()
                s["said"], s["state"] = t.run(job, **s["args"]), "done"
            except tools.Unavailable as e:
                s["said"], s["state"] = str(e), "unavailable"
            except tools.Trouble as e:
                s["said"], s["state"] = str(e), "stopped" if job.stopped else "failed"
            except Exception as e:           # a surprise in one tool must not end her
                s["said"], s["state"] = "Stopped, as you asked." if job.stopped else f"Something unexpected went wrong ({type(e).__name__}).", "stopped" if job.stopped else "failed"
            if s["state"] != "done":
                task.state = s["state"]
        watch.cancel()
        if task.state == "running":
            task.state = "done"
        task.undo = job.undo
        with self.lock:
            self.now = None
            self.past = (self.past + [task.plain()])[-KEEP:]
            self.save()
        self.changed(task)
        if done:
            done(task)

    def stop(self):
        """Emergency stop: ends the running program and skips the rest"""
        t = self.now
        if t and t.job:
            t.job.stop()
            return True
        return False

    def save(self):
        try:
            conf.write(HISTORY, json.dumps(self.past))
        except OSError:
            pass

    def clear(self):
        self.past = []
        self.save()

    def undo(self):
        """Put back the files of the latest task that moved any"""
        for t in reversed(self.past):
            if t.get("undo"):
                steps, t["undo"] = t["undo"], []
                said = tools.undo(tools.Job(self.main), steps)
                self.save()
                return said
        raise tools.Trouble("There's nothing to undo.")


# ---- reminders ----
REMIND = conf.HOME / "karasu/reminders.json"


def reminders():
    try:
        return sorted(({"at": float(r["at"]), "text": str(r["text"])} for r in json.loads(REMIND.read_text(encoding="utf-8"))), key=lambda r: r["at"])
    except (OSError, ValueError, KeyError, TypeError):
        return []


def keep(rows):
    conf.write(REMIND, json.dumps(rows))


def due(now=None):
    """Take out what is due and return it"""
    now, rows = now or time.time(), reminders()
    hit = [r for r in rows if r["at"] <= now]
    if hit:
        keep([r for r in rows if r["at"] > now])
    return hit


def when_text(t):
    d, today = datetime.datetime.fromtimestamp(t), datetime.date.today()
    day = {0: "today", 1: "tomorrow"}.get((d.date() - today).days, f"on {d:%A, %d %B}".replace(" 0", " "))
    return f"{day} at {d:%H:%M}"


@tools.tool("reminders", "Set a reminder", text="what to say", at="time as seconds since 1970")
def remind(job, text, at):
    at = float(at)
    if at < time.time() - 5:
        raise tools.Trouble("That time has already passed.")
    keep(reminders() + [{"at": at, "text": text[:300]}])
    if not any(r["at"] == at for r in reminders()):
        raise tools.Trouble("I couldn't write it down.")
    return f"I'll remind you {when_text(at)}: {text}." if at - time.time() > 3600 else f"Okay! {text[0].upper() + text[1:]}, at {datetime.datetime.fromtimestamp(at):%H:%M}."


@tools.tool("reminders", "List reminders")
def list_reminders(job):
    r = reminders()
    return "Coming up:\n" + "\n".join(f"{n}. {when_text(x['at'])}: {x['text']}" for n, x in enumerate(r, 1)) if r else "You have no reminders."


@tools.tool("reminders", "Cancel a reminder", which="number in the list, or all")
def cancel_reminder(job, which="1"):
    r = reminders()
    if not r:
        raise tools.Trouble("You have no reminders.")
    if which == "all":
        keep([])
        return "All reminders are gone."
    if not str(which).isdigit() or not 1 <= int(which) <= len(r):
        raise tools.Trouble(f"Which one? There {'is 1' if len(r) == 1 else f'are {len(r)}'}.")
    gone = r.pop(int(which) - 1)
    keep(r)
    return f"Cancelled: {gone['text']}."
