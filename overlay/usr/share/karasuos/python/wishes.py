"""Understands plain requests such as "make a folder called Electronics on my desktop" without any AI.

plan(text) gives a Wish: the steps to take, or an answer that needs no steps, or None when it isn't a request like that.
"""
import datetime, re, time
from dataclasses import dataclass, field

import coding, tasks, tools

WHERE = r"(?:(?:on|in|into|to|from|inside|under)\s+)?(?:my\s+|the\s+)?(desktop|downloads?|documents?|pictures|photos|images|music|videos|movies|home)(?:\s+folder)?"
NUMBER = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "half an": .5}
UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


@dataclass
class Wish:
    title: str = ""
    steps: list = field(default_factory=list)
    say: str = ""               # an answer, when nothing has to be done
    write: dict = None          # a program that has to be written by an AI first
    read: str = ""              # "summary": let the AI put the result in its own words


def when(text, now=None):
    """(seconds since 1970, the text without the time) or None"""
    now = now or datetime.datetime.now()
    m = re.search(r"\b(?:in|for|after)\s+(half an|an?|one|two|three|four|five|ten|fifteen|twenty|thirty|\d+(?:\.\d+)?)\s*(s(?:ec(?:ond)?s?)?|m(?:in(?:ute)?s?)?|h(?:(?:ou)?rs?)?|d(?:ays?)?|w(?:eeks?)?)\b", text, re.I)
    if m:
        n = NUMBER.get(m[1].lower()) or float(m[1])
        return now.timestamp() + n * UNIT[m[2][0].lower()], (text[:m.start()] + " " + text[m.end():])
    clock = re.search(r"\b(?:at\s+|by\s+)?(?:(noon|midnight)|(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)|(?:at\s+)(\d{1,2})(?::(\d{2}))?|(\d{1,2}):(\d{2}))\b\.?", text, re.I)
    day = re.search(r"\b(?:on\s+)?(today|tonight|tomorrow(?: morning| evening| afternoon)?|this evening|next week|" + "|".join(DAYS) + r")\b", text, re.I)
    if not clock and not day:
        return None
    d = day[1].lower() if day else ""
    if clock:
        if clock[1]:
            h, mi = (12 if clock[1].lower() == "noon" else 0), 0
        else:
            h, mi = int(clock[2] or clock[5] or clock[7]), int(clock[3] or clock[6] or clock[8] or 0)
            half = (clock[4] or "").lower().replace(".", "")
            if h > 23 or mi > 59 or half and not 1 <= h <= 12:
                return None
            h = h % 12 + (12 if half == "pm" else 0) if half else h + 12 if h < 12 and ("evening" in d or "tonight" in d or "afternoon" in d) else h
    else:
        h, mi = {"tonight": 20, "this evening": 19, "tomorrow evening": 19, "tomorrow afternoon": 15, "today": 18}.get(d, 9), 0
    t = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if d.startswith("tomorrow"):
        t += datetime.timedelta(days=1)
    elif d in DAYS:
        t += datetime.timedelta(days=(DAYS.index(d) - now.weekday()) % 7)
        t += datetime.timedelta(days=7 if t <= now else 0)
    elif d == "next week":
        t += datetime.timedelta(days=7)
    elif t <= now and not day:
        # "at 7" said at 15:00 means this evening, not tomorrow morning
        t += datetime.timedelta(hours=12) if clock and not clock[1] and not clock[4] and h < 12 and t + datetime.timedelta(hours=12) > now else datetime.timedelta(days=1)
    for x in sorted(filter(None, (clock, day)), key=lambda x: -x.start()):
        text = text[:x.start()] + " " + text[x.end():]
    return t.timestamp(), text


def polite(text):
    t = " ".join(text.strip().split())
    t = re.sub(r"^(?:hey |hi |ok |okay )?(?:karasu(?:-chan)?[,!:. ]+)?", "", t, flags=re.I)
    t = re.sub(r"^(?:(?:can|could|would|will) you (?:please |maybe )?|please |i(?:'d| would) like you to |i (?:want|need) you to |help me (?:to )?|go ahead and |let's |i want to |i need to |i'd like to )+", "", t, flags=re.I)
    return re.sub(r"[ ,]*(?:please|for me|thanks|thank you|, karasu)?[.!? ]*$", "", t, flags=re.I)


def name_of(t):
    return re.sub(r"^(?:called|named|titled)\s+", "", t.strip(), flags=re.I).strip(" \"'\u201c\u201d")


def one(t):
    """A single request"""
    g = lambda p: re.fullmatch(p, t, re.I)
    W = lambda title, *steps, **k: Wish(title, list(steps), **k)
    # programs written by an AI
    if m := g(r"(?:write|create|make|build|code|program)(?: me)? (?:an? |the )?(?:simple |small |little |basic )?(.{2,80}?) (?:in|using|with) (c\+\+|cpp|c|python3?|py|bash|shell)(?: (?:script|program))?(.*)"):
        lang, rest = coding.language(m[2]), m[3].lower()
        if not re.fullmatch(r"(?:[ ,]*(?:and|then|and then)?[ ,]*(?:compile|build|run|test|execute|start|try)(?: it| that)?)*", rest):
            return None
        return Wish(f"Write {m[1]} in {lang}", write={"what": m[1], "language": lang, "run": bool(re.search("run|test|execute|start|try", rest)), "build": bool(rest.strip())})
    if m := g(r"(?:write|create|make|build)(?: me)? (?:an? |the )?(?:simple |small |little |basic )?(?:website|web ?page|home ?page|site)(?: (?:for|about) (.{2,80}))?"):
        return Wish(f"Make a website for {m[1] or 'you'}", write={"what": f"a website about {m[1] or 'its owner'}", "language": "website", "run": True, "build": False, "name": m[1] or "My website"})
    if m := g(r"(run|build|compile|open|edit|test) (?:the |my )?project (.{1,60})"):
        n, v = name_of(m[2]), m[1].lower()
        return W(f"{v.capitalize()} {n}", *{"run": [("play_project", {"name": n})], "test": [("build_project", {"name": n}), ("run_project", {"name": n})], "build": [("build_project", {"name": n})], "compile": [("build_project", {"name": n})]}.get(v, [("edit_project", {"name": n})]))
    # files
    if m := g(rf"(?:create|make|add|new)(?: me)?(?: an?| another)?(?: new)? (?:folder|directory)(?: {WHERE})? (?:called |named )(.+?)(?: (?:on|in|inside) (?:my |the )?(desktop|downloads|documents|pictures|music|videos|home)(?: folder)?)?"):
        return W("Create a folder", ("make_folder", {"name": name_of(m[2]), "where": m[3] or m[1] or "home"}))
    if m := g(r"(?:create|write|make|save)(?: me)?(?: an?)?(?: new)? (?:note|text file|file|document)(?: (?:called |named |titled )(.+?))?(?: (?:that says|saying|with(?: the text)?|:) ?(.+))?"):
        if m[1] or m[2]:
            return W("Write a file", ("write_note", {"name": name_of(m[1] or "Note"), "text": (m[2] or "").strip(" \"'"), "where": "documents"}))
    if m := g(rf"(?:find|show|list|what are|what's|which are)(?: me)?(?: the| my)? (?:largest|biggest|big|huge) files?(?: {WHERE})?") or g(rf"what(?:'s| is) (?:taking up|using|eating)(?: all)?(?: my| the| up)* (?:space|disk|storage)(?: {WHERE})?"):
        return W("Find the largest files", ("largest_files", {"where": m[1] or "home"}))
    kinds = r"(pdf|picture|photo|image|video|movie|song|document|archive|zip|spreadsheet|text file|file)s?"
    if m := g(rf"(?:find|search for|look for|locate|where(?:'s| is| are)|show me)(?: me)?(?: all)?(?: the| my| that| a)*(?: (.+?))?? {kinds}(?: (?:called|named) (.+?))?(?: (?:that )?(?:i |we )?(?:downloaded|saved|made|got|edited|from|changed|took))?(?: {WHERE})?(?: (?:from )?(today|yesterday|this week))?"):
        down = "downloaded" in t.lower()
        return W("Find files", ("find_files", {"name": name_of(m[3] or m[1] or ""), "kind": m[2].lower(), "where": m[4] or ("downloads" if down else ""), "when": (m[5] or "").lower()}))
    if m := g(rf"(?:find|search for|locate|look for) (?:the |my |a )?(?:file )?(?:called |named )?([\w .-]+\.\w{{1,5}}|(?:file|files) .+)(?: {WHERE})?"):
        return W("Find files", ("find_files", {"name": m[1], "where": m[2] or ""}))
    if m := g(r"rename (?:the |my )?(?:file |folder )?(.+?) (?:to|as|into) (.+)"):
        return W("Rename", ("rename", {"name": name_of(m[1]), "new": name_of(m[2])}))
    if g(r"(?:suspend|sleep|go to sleep|put (?:the |my )?(?:computer|laptop) to sleep|suspend (?:the |my )?(?:computer|laptop))(?: now)?"):
        return W("Go to sleep", ("suspend", {}))
    if m := g(r"(?:move|put) (?:the |my )?(?:file |folder )?(.+?) (?:in|into|to|on|onto|inside) (?:my |the )?(.+?)(?: folder)?"):
        return W("Move", ("move", {"name": name_of(m[1]), "to": name_of(m[2])}))
    if m := g(r"(?:delete|remove|trash|throw away) (?:the |my )?(?:file|folder|picture|document|video) (.+)") or g(r"(?:delete|trash|throw away) (?:the |my )?(.+\.\w{1,5})"):
        return W("Move to the trash", ("trash", {"name": name_of(m[1])}))
    if m := g(rf"(?:organi[sz]e|sort|tidy|clean up|arrange)(?: up)?(?: all)? {WHERE}(?: (?:by|into|based on) (?:folders by )?(date|month|year|kind|type|folders))?"):
        by = "date" if (m[2] or "").lower() in ("date", "month", "year") else "kind"
        return W(f"Sort {m[1].lower()} by {by}", ("organize", {"where": m[1].lower(), "by": by}))
    if g(r"undo(?: that| it| the last (?:one|thing|change))?|put (?:it|that|them|everything) back"):
        return Wish("undo")
    # reminders before anything with "open" or a time in it
    if m := g(r"(?:set|start|make)(?: me)?(?: an?| the)? (?:timer|countdown)(?: for| of)? (.+)") or g(r"(.+?)[- ](?:timer)"):
        w = when("in " + re.sub(r"^(?:for|in) ", "", m[1]).replace("-", " "))
        return W("Set a timer", ("remind", {"text": "your timer is done", "at": w[0]})) if w else None
    if m := g(r"(?:set|make)(?: me)?(?: an?| the)? alarm (.+)") or g(r"wake me(?: up)? (.+)"):
        w = when(re.sub(r"^for (?=\d|noon|tomorrow)", "at ", m[1]))
        return W("Set an alarm", ("remind", {"text": "it's time! This is your alarm", "at": w[0]})) if w else None
    if m := g(r"(?:set|make|create|add)(?: me)?(?: an?| the)? reminder(.*)") or g(r"remind me(.*)"):
        w = when(re.sub(r"^ for (?=\d|noon|tomorrow|today|tonight)", " ", m[1]))
        if not w:
            return Wish(say="Sure! When should I remind you? For example: remind me tomorrow at 8 to call grandma.")
        what = re.sub(r"^(?:[ ,]*(?:to|that|about|for)\b)+", "", " ".join(w[1].split()), flags=re.I).strip(" ,.")
        return W("Set a reminder", ("remind", {"text": what or "you asked me to remind you", "at": w[0]}))
    if g(r"(?:what are|show|list)(?: me)?(?: my| all)* (?:reminders|alarms|timers)|(?:my )?reminders"):
        return W("List reminders", ("list_reminders", {}))
    if m := g(r"(?:cancel|delete|remove|clear|stop) (?:my |the )?(all )?(?:my )?(?:reminder|alarm|timer)s?(?: (?:number )?(\d+))?"):
        return W("Cancel a reminder", ("cancel_reminder", {"which": "all" if m[1] or "s" == t[-1:] and not m[2] else m[2] or "1"}))
    # programs
    if m := g(r"(?:open|start|launch) (?:the |my )?(?:firefox|browser|web browser|chromium) and (?:search|look)(?: for| up)? (.+)") or g(r"(?:search|google|look up|look for)(?: the (?:web|internet))?(?: for)? (.+?) (?:in|on|with|using) (?:the |my )?(?:browser|firefox|internet|web|google)") or g(r"(?:google|search the (?:web|internet) for|search online for) (.+)"):
        return W("Search in the browser", ("browser_search", {"query": name_of(m[1])}))
    if m := g(r"(?:open|go to|visit|show me)(?: the)?(?: website| site| page)? ((?:https?://)?[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|io|dev|edu|gov|info|de|uk|jp|ca|co|me|tv|app|xyz)(?:/\S*)?)"):
        return W("Open a website", ("open_site", {"address": m[1]}))
    if m := (g(r"install (?:me )?(?:the |a |an )?(?:program |app |package )?(.{2,60})") or g(r"(?:get|download|add) (?:me )?(?:the |a |an )?(?:program|app|package) (?:called )?(.{2,60})")):
        if not re.search(r"\b(update|updates|driver)s?\b", m[1], re.I):
            return W(f"Install {name_of(m[1])}", ("install", {"package": name_of(m[1])}))
    if m := g(r"(?:uninstall|remove) (?:the )?(?:program |app |package )?(.{2,60})"):
        return W(f"Remove {name_of(m[1])}", ("uninstall", {"package": name_of(m[1])}))
    if g(r"(?:check|see|look)(?: for| whether| if)?(?: there are| my (?:system|computer) (?:needs|has))?(?: any)? updates?(?: available)?|(?:are there|do i have|any)(?: any)?(?: new)? updates?|is (?:my (?:system|computer)|everything) up to date"):
        return W("Check for updates", ("check_updates", {}))
    if g(r"(?:what|which)(?: program| app| programs| apps)?(?: is| are|'s) (?:using|eating|taking|hogging)(?: up)?(?: all| the| most| so much| my)*(?: of)?(?: my| the)? (?:memory|ram|cpu|processor|power|resources)|show (?:the )?(?:busiest|heaviest) (?:programs|apps)"):
        return W("Find the busiest programs", ("busiest", {}))
    if m := g(r"(?:switch|go|change)(?: over| back)? to (?:the |my )?(.{2,40}?)(?: window)?"):
        return W("Switch window", ("switch_window", {"name": name_of(m[1])}))
    if m := g(r"(?:close|quit|exit) (?:the |my |all )?(.{2,40}?)(?: window| windows| app)?"):
        return W(f"Close {name_of(m[1])}", ("close_app", {"name": name_of(m[1])}))
    if g(r"(?:what|which) windows are open|(?:list|show)(?: me)?(?: my| the| all)*(?: open)? windows|what(?:'s| is) open"):
        return W("List windows", ("list_windows", {}))
    if g(r"(?:what|which) (?:window|app|program) (?:is this|am i (?:in|using)|is in front|is active)|what am i looking at"):
        return W("Look at the window in front", ("active_window", {}))
    if m := g(r"open (?:the |my )?(?:file )?(.+\.\w{1,5})"):
        return W("Open a file", ("open_file", {"name": name_of(m[1])}))
    if m := g(r"(?:open|start|launch|run) (?:the |my |up )?(.{2,40}?)(?: app| program)?"):
        if tools.program(name_of(m[1])):
            return W(f"Open {name_of(m[1])}", ("open_app", {"name": name_of(m[1])}))
    # controls
    if m := g(r"(?:set |turn |change |put )?(?:the |my )?(?:volume|sound) (?:to |at )?(\d{1,3}) ?%?") or g(r"(?:turn |put )?(?:the |my )?(?:volume|sound|it) (up|down)|(?:volume )?(louder|quieter)") or g(r"(?:turn )(up|down) (?:the |my )?(?:volume|sound|music)"):
        v = next(x for x in m.groups() if x).lower()
        return W("Change the volume", ("volume", {"level": {"louder": "up", "quieter": "down"}.get(v, v)}))
    if m := g(r"(mute|unmute)(?: (?:the |my )?(?:sound|volume|computer|it|audio))?"):
        return W("Change the volume", ("volume", {"level": m[1].lower()}))
    if m := g(r"(?:set |turn |change |put )?(?:the |my )?(?:screen )?brightness (?:to |at )?(\d{1,3}|up|down) ?%?") or g(r"(?:turn )(up|down) (?:the |my )?(?:screen )?brightness") or g(r"(?:make )?(?:the |my )?(?:screen )?(brighter|dimmer|darker)(?: screen)?"):
        return W("Change the brightness", ("brightness", {"level": {"brighter": "up", "dimmer": "down", "darker": "down"}.get(m[1].lower(), m[1].lower())}))
    if m := g(r"(?:turn |switch )(on|off) (?:the |my )?(wi-?fi|bluetooth|notifications?)") or g(r"(?:turn |switch )(?:the |my )?(?:wi-?fi|bluetooth|notifications?) (on|off)"):
        kind = "wifi" if re.search("wi-?fi", t, re.I) else "bluetooth" if "bluetooth" in t.lower() else "notifications"
        return W(f"Turn {kind} {m[1].lower()}", (kind, {"on": m[1].lower()}))
    if g(r"(?:turn on |enable )?do not disturb(?: on)?"):
        return W("Do not disturb", ("notifications", {"on": "off"}))
    if g(r"(?:show|list|what|which|find)(?: me)?(?: the| nearby| available)* (?:wi-?fi )?networks(?: (?:are )?(?:nearby|available|around))?"):
        return W("List networks", ("wifi_list", {}))
    if g(r"(?:what|which|list|show)(?: me)?(?: my| the| usb| connected)*(?: devices| usb devices| peripherals)(?: are (?:connected|plugged in))?"):
        return W("List devices", ("devices", {}))
    # online
    if m := g(r"(?:what(?:'s| is| will) (?:the )?weather(?: be)?(?: like)?|how(?:'s| is) the weather|weather|(?:will|is) it (?:going to )?(?:rain|raining|snow|snowing|cold|hot|warm)|check the weather|(?:the )?weather forecast|do i need an umbrella)(?: (?:in|for|at) (.+?))?(?: (?:right )?(now|today|tomorrow))?(?: (?:in|for|at) (.+?))?"):
        return W("Get the weather", ("weather", {"town": m[1] or m[3] or "", "day": "tomorrow" if (m[2] or "").lower() == "tomorrow" else "today"}))
    if g(r"(?:what(?:'s| is| are)(?: in)? (?:the )?(?:latest |today's |current )?(?:news|headlines)(?: today)?|(?:show|read|get|tell)(?: me)?(?: the)?(?: latest| today's)? (?:news|headlines)|news|headlines|any news)"):
        return W("Read the headlines", ("news", {}))
    if m := g(r"(?:look up|wikipedia|search wikipedia for|look for information (?:on|about)|research) (.+?)(?: on wikipedia)?"):
        return W("Look it up", ("lookup", {"topic": name_of(m[1])}))
    if m := g(r"(summari[sz]e|read)(?: me)?(?: the)?(?: page| article| website| site)?(?: at)? ((?:https?://)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?)"):
        if "://" in m[2] or not re.search(r"\.(txt|md|pdf|odt|docx?|png|jpe?g)$", m[2], re.I):
            return W("Read a page", ("read_page", {"address": m[2]}), read="summary" if m[1].lower().startswith("summ") else "")
    # numbers
    if m := g(r"(?:convert |what(?:'s| is) |how much is |how many \w+ (?:is|are) )?(-?[\d.,]+) ?(°?[a-z/]+) (?:in|to|into|as) (°?[a-z/]+)"):
        try:
            r = tools.convert(float(m[1].replace(",", "")), m[2], m[3])
        except ValueError:
            r = None
        if r:
            return Wish(say=f"{m[1]} {m[2]} is {r}.")
    r = tools.calculate(re.sub(r"^(?:what(?:'s| is)|calculate|compute|how much is|solve)\s+", "", t, flags=re.I))
    if r:
        return Wish(say=f"That's {r}.")
    if g(r"(?:can|could) (?:this|my) (?:computer|laptop) run (?:an? |its own |a local )?(?:ai|llm|language model|local ai).*|(?:which|what) (?:ai|model)s? (?:fits?|can i run).*"):
        return Wish(say=tools.advice())
    return None


def plan(text):
    """A Wish for this text, or None. "Do this and then that" becomes several steps if every part is understood."""
    t = polite(text)
    if not t or len(t) > 400:
        return None
    chain = re.search(r"\bthen\b", t, re.I)
    w = one(t)
    if w and not (chain and w.steps):
        return w
    parts = [p for p in re.split(r"\s*(?:,?\s+and then\s+|,?\s+then\s+|;\s*|,\s+and\s+|\s+and\s+|,\s+)", t) if p]
    if 1 < len(parts) <= 5:
        found = [one(polite(p)) for p in parts]
        if all(f and f.steps for f in found):
            return Wish(", then ".join(f.title[0].lower() + f.title[1:] if n else f.title for n, f in enumerate(found)), sum((f.steps for f in found), []))
    return w


def describe(steps):
    """The plan in plain words, before it runs"""
    out = []
    for name, a in steps:
        t = tools.TOOLS[name]
        show = {k: v for k, v in a.items() if v and k not in ("text", "at")}
        extra = f" {tasks.when_text(float(a['at']))}" if name == "remind" and a.get("at") else ""
        out.append(t.title + (": " + ", ".join(str(v)[:80] for v in show.values()) if show else "") + extra)
    return "\n".join(f"{n}. {x}" for n, x in enumerate(out, 1)) if len(out) > 1 else out[0]


# ---- letting an AI choose the tools, for requests the rules above don't know ----
ACTION = re.compile(r"\b(open|close|launch|start|create|make|write|rename|move|copy|delete|organi[sz]e|sort|find|search|install|uninstall|remove|set|turn|change|remind|check|show|list|run|build|compile|download|play|switch|look up|put)\b", re.I)


def ai_request(text):
    """(messages, answer format) asking for a plan as JSON. The AI only picks from the list, it can't add to it."""
    listing = "\n".join(f"{t.name}({', '.join(t.args)}): {t.title}" + (". " + "; ".join(f"{k} = {v}" for k, v in t.args.items()) if t.args else "") for t in tools.TOOLS.values() if t.group != "code")
    now = datetime.datetime.now()
    rules = ("You turn one request into steps for a computer. Use only these tools:\n" + listing +
             f"\n\nIt is {now:%A %d %B %Y, %H:%M}, which is {int(now.timestamp())} in seconds since 1970. Answer with JSON: {{\"steps\": [{{\"tool\": \"...\", \"args\": {{...}}}}]}}. "
             "Use as few steps as possible, at most 6. If it isn't something these tools can do, or it's just conversation, answer {\"steps\": []}. Never invent file names.")
    schema = {"type": "object", "properties": {"steps": {"type": "array", "maxItems": 6, "items": {"type": "object", "properties": {"tool": {"type": "string", "enum": [t.name for t in tools.TOOLS.values() if t.group != "code"]}, "args": {"type": "object"}}, "required": ["tool", "args"]}}}, "required": ["steps"]}
    return [{"role": "system", "content": rules}, {"role": "user", "content": text}], {"type": "json_schema", "json_schema": {"name": "plan", "schema": schema}}


def from_ai(answer):
    """Steps from an AI's JSON, checked like any other plan. None when it has none."""
    import json
    m = re.search(r"\{.*\}", answer, re.S)
    try:
        steps = json.loads(m[0]).get("steps") if m else None
        steps = [(s["tool"], s.get("args") or {}) for s in steps or []]
        return tasks.check(steps) if steps else None
    except (ValueError, KeyError, TypeError, AttributeError, tools.Trouble):
        return None


def code_request(what, lang, broken="", error=""):
    names = {"c": "C", "c++": "C++", "python": "Python 3", "bash": "Bash", "website": "a single HTML file with its CSS inside"}
    ask = f"Write {what} in {names[lang]}. One complete file, no external libraries or downloads, clear names, short helpful comments, and check the user's input. Answer with only the code in one code block."
    if broken:
        ask += f"\n\nYour earlier version:\n```\n{broken[:12000]}\n```\nIt failed with:\n{error[:2000]}\nFix it and give the whole file again."
    return [{"role": "system", "content": "You are a careful programmer. You answer with code only."}, {"role": "user", "content": ask}]
