"""Building and running programs in a closed box (bubblewrap).

Inside, a program sees the system read-only and one project folder it can write to. It has no
network unless you allow it, can't see your other files or programs, and has limits on time, memory and file size.
"""
import os, re, shutil
from pathlib import Path

import conf, tools
from tools import Trouble, Unavailable, tool

LANGUAGES = {"c": ("main.c", ["gcc", "-Wall", "-Wextra", "-O1", "-g", "-o", "program", "main.c", "-lm"], ["./program"]), "c++": ("main.cpp", ["g++", "-Wall", "-Wextra", "-O1", "-g", "-o", "program", "main.cpp"], ["./program"]),
             "python": ("main.py", ["python3", "-m", "py_compile", "main.py"], ["python3", "main.py"]), "bash": ("main.sh", ["bash", "-n", "main.sh"], ["bash", "main.sh"]), "website": ("index.html", None, None)}
ALSO = {"cpp": "c++", "py": "python", "python3": "python", "shell": "bash", "sh": "bash", "html": "website", "web page": "website", "webpage": "website", "web": "website"}


def language(name):
    n = name.strip().lower()
    return ALSO.get(n, n) if ALSO.get(n, n) in LANGUAGES else None


def projects():
    d = tools.HOMEDIR / "Projects"
    d.mkdir(exist_ok=True)
    return d


def box(folder, argv, terminal=False):
    """The command that runs argv inside the box"""
    if not shutil.which("bwrap") or not shutil.which("prlimit"):
        raise Unavailable("The closed box for running code (bubblewrap) isn't installed.")
    lim = conf.load()["limits"]
    out = ["prlimit", f"--cpu={lim['code_seconds']}", f"--as={lim['code_memory'] * 2**20}", f"--fsize={lim['code_file'] * 2**20}", "--nofile=256", "--core=0", f"--nproc={mine() + 100}",
           "bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/work", "--setenv", "LANG", "C.UTF-8", "--setenv", "TERM", os.environ.get("TERM", "xterm") if terminal else "dumb",
           "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--size", str(64 * 2**20), "--tmpfs", "/tmp", "--bind", str(folder), "/work", "--chdir", "/work", "--hostname", "box"]
    for d in ("bin", "sbin", "lib", "lib64", "lib32"):
        p = Path("/", d)
        out += ["--symlink", os.readlink(p), f"/{d}"] if p.is_symlink() else ["--ro-bind", str(p), str(p)] if p.is_dir() else []
    for f in ("/etc/ld.so.cache", "/etc/alternatives", "/etc/passwd"):
        out += ["--ro-bind", f, f] if Path(f).exists() else []
    if lim["code_network"]:
        out += ["--share-net"] + sum((["--ro-bind", f, f] for f in ("/etc/resolv.conf", "/etc/ssl", "/etc/hosts") if Path(f).exists()), [])
    elif not terminal:
        out += ["--new-session"]
    return out + ["--"] + argv


def mine():
    """How many processes and threads you have now, so runaway programs can't fill the computer with copies"""
    n = 0
    for p in Path("/proc").glob("[0-9]*"):
        try:
            n += len(os.listdir(p / "task")) if p.stat().st_uid == os.getuid() else 0
        except OSError:
            pass
    return n


def folder_for(name):
    d = tools.inside(projects() / tools.clean_name(name), True)
    return d


def kind_of(d):
    for lang, (f, _, _) in LANGUAGES.items():
        if (d / f).exists():
            return lang
    raise Trouble(f"I don't see a project I can build in {tools.nice(d)}.")


@tool("code", "Save a program as a project", name="project name", language="c, c++, python, bash or website", text="the whole source file")
def save_project(job, name, language, text):
    lang = globals()["language"](language)
    if not lang:
        raise Unavailable(f"I can't build {language} yet. I know C, C++, Python, Bash and simple websites.")
    d, f = folder_for(name), LANGUAGES[lang][0]
    d.mkdir(exist_ok=True)
    if (d / f).exists():
        n = 1
        while (d / f"{f}.backup{n}").exists():
            n += 1
        (d / f).rename(d / f"{f}.backup{n}")         # the version from before is always kept
    (d / f).write_text(text.rstrip() + "\n", encoding="utf-8")
    return f"I saved it as {tools.nice(d / f)}."


@tool("code", "Build a project", name="project name")
def build_project(job, name):
    d = folder_for(name)
    lang = kind_of(d)
    how = LANGUAGES[lang][1]
    if not how:
        return "A website needs no building."
    code, out = job.run(box(d, how), conf.load()["limits"]["code_seconds"] + 10)
    out = out.strip()
    if code:
        raise Trouble("It doesn't build yet:\n" + out[:1500])
    return "It builds without errors." + (f" The compiler had this to say:\n{out[:800]}" if out else "")


@tool("code", "Run a project", name="project name", typed="what to type into it, if anything")
def run_project(job, name, typed=""):
    d = folder_for(name)
    lang, lim = kind_of(d), conf.load()["limits"]
    if lang == "website":
        job.run(["gio", "open", d / "index.html"], 15)
        return "I opened the page."
    argv = LANGUAGES[lang][2]
    if argv[0] == "./program" and not (d / "program").exists():
        raise Trouble("It hasn't been built yet.")
    code, out = job.run(box(d, argv), lim["code_seconds"] + 5, stdin=typed + "\n" if typed else "", limit=100_000)
    out = out.strip()
    if code:
        why = {137: "it was stopped for using too much", 139: "it crashed (segmentation fault)", 152: "it used up its processor time"}.get(code, f"it ended with code {code}")
        raise Trouble(f"It ran, but {why}." + (f"\n{out[-1000:]}" if out else ""))
    return "It ran and finished cleanly." + (f" It said:\n{out[:1200]}" if out else " It printed nothing.")


@tool("code", "Run a project in a terminal", name="project name")
def play_project(job, name):
    d = folder_for(name)
    if LANGUAGES[kind_of(d)][2] is None:
        return run_project(job, name)
    job.launch(["xfce4-terminal", "--disable-server", "--title", d.name, "--hold", "-x", "karasu-run", str(d)])
    return f"{d.name} is open in a terminal, so you can type into it."


@tool("code", "Open a project in the editor", name="project name")
def edit_project(job, name):
    d = folder_for(name)
    f = d / LANGUAGES[kind_of(d)][0]
    job.launch(["geany", str(f)])
    return f"{f.name} is open in the editor."


def so_far(reply):
    """The code in an answer that is still being written"""
    return (reply.split("```", 1)[1].split("\n", 1)[-1].split("```", 1)[0] if reply.count("```") and "\n" in reply.split("```", 1)[1] else "" if "`" in reply[:400] else reply).strip("\n")


def pull_code(reply, lang):
    """The source code inside an AI's answer"""
    blocks = re.findall(r"```[\w+-]*\n(.*?)```", reply, re.S)
    text = max(blocks, key=len) if blocks else reply if "```" not in reply else reply.split("```", 1)[1].split("\n", 1)[-1]
    text = text.strip("\n")
    must = {"c": "main", "c++": "main", "website": "<"}.get(lang, "")
    if len(text) < 10 or must not in text or len(text) > 60_000:
        raise Trouble("The AI didn't give me a complete program. Ask again, perhaps with a smaller goal.")
    return text
