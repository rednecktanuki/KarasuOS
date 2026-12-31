"""KarasuOS settings: one small file that every KarasuOS program shares."""
import json, os
from pathlib import Path

SHARE = Path(os.environ.get("KARASU_SHARE", "/usr/share/karasuos"))
HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
FILE = HOME / "karasuos/settings.json"
DEFAULTS = {
    "karasu": {
        "visible": True, "pack": "karasu-classic", "height": 156, "x": None, "y": None, "opacity": 1.0,
        "motion": "full", "above": False, "hide_fullscreen": True, "profile": "standard", "casual": True,
        "chatter": 1.0, "typewriter": True, "text_size": 10.5, "timestamps": False, "use_ai": True,
        "quiet_hours": False, "quiet_from": 23, "quiet_to": 8,
        "react": {"battery": True, "network": True, "drives": True, "updates": True, "system": True, "time": True},
    },
    "panel": {"mode": "standard", "opacity": 0.62, "scale": 1.0, "x": None, "y": None, "locked": False,
              "show": {"battery": True, "cpu": True, "memory": True, "storage": True, "network": True}},
    "sound": {"on": True, "volume": 0.6, "events": {}},
    "allow": {"apps": True, "files": True, "controls": True, "reminders": True, "software": True, "power": True, "code": False, "web": False, "screen": False},
    "limits": {"code_seconds": 10, "code_memory": 512, "code_file": 50, "code_network": False, "task_minutes": 30, "low_memory": 250, "ai_context": 12},
    "web": {"town": "", "fahrenheit": False, "news": "https://feeds.bbci.co.uk/news/rss.xml"},
    "desktop": {"icons": True, "clean": False, "wallpaper": "auto"},
}
CHOICES = {"motion": ("full", "reduced", "still"), "profile": ("quiet", "standard", "companion", "chaotic", "professional"),
           "mode": ("off", "compact", "standard", "advanced")}
LIMITS = {"height": (80, 400), "opacity": (0.2, 1), "chatter": (0, 3), "text_size": (8, 20), "volume": (0, 1), "scale": (0.7, 2),
          "code_seconds": (1, 300), "code_memory": (64, 8192), "code_file": (1, 2000), "task_minutes": (1, 240), "low_memory": (100, 4000), "ai_context": (2, 40),
          "quiet_from": (0, 23), "quiet_to": (0, 23)}


def merge(base, new):
    """Take only values that make sense, so a damaged file can never stop the desktop."""
    out = {}
    for k, v in base.items():
        n = new.get(k) if isinstance(new, dict) else None
        if isinstance(v, dict):
            out[k] = {**v, **{a: b for a, b in (n or {}).items() if isinstance(b, bool)}} if k == "events" else merge(v, n or {})
        elif k in ("x", "y"):
            out[k] = int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) else None
        elif isinstance(v, bool):
            out[k] = n if isinstance(n, bool) else v
        elif isinstance(v, (int, float)):
            lo, hi = LIMITS.get(k, (-1e9, 1e9))
            out[k] = type(v)(min(hi, max(lo, n))) if isinstance(n, (int, float)) and not isinstance(n, bool) else v
        else:
            out[k] = n if isinstance(n, str) and n in CHOICES.get(k, (n,)) and "/" not in (n if k == "pack" else "") else v
    return out


def load():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        try:  # settings from before the system was renamed
            data = json.loads((HOME / "ravenos/settings.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
    return merge(DEFAULTS, data)


def save(settings):
    write(FILE, json.dumps(settings, indent=1))


def write(path, text):
    """Replace a private file in one step, so a power cut leaves the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as h:
        h.write(text)
    os.replace(tmp, path)
