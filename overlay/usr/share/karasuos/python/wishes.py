"""Understands plain requests such as "make a folder called Electronics on my desktop" without any AI.

plan(text) gives a Wish: the steps to take, or an answer that needs no steps, or None when it isn't a request like that.
"""
import datetime, difflib, re, time
from dataclasses import dataclass, field

import coding, conf, tasks, tools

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
    slot: dict = None           # a question she asked back: {"tool", "args", "want"}. The next message may answer it
    choices: list = field(default_factory=list)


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


# ---- spelling, weather and searches: said in many ways, often in a hurry ----
MEANT = ("weather", "forecast", "temperature", "tomorrow", "umbrella", "headlines")
REAL = {"whether", "wealthier", "weathers", "weathered", "forecasts", "temperatures", "umbrellas"}


def spelled(text, only=MEANT):
    """Fix the usual typos in a few words that matter. Names after "called" stay as they are."""
    head, sep, tail = re.match(r"(.*?)(\b(?:called|named|titled)\b|$)(.*)", text, re.I | re.S).groups()
    def fix(m):
        w = m[0].lower()
        if w in only or w in REAL or len(w) < 3:
            return m[0]
        if w in ("tmrw", "tmr", "tmrrw", "tomo", "2morrow", "tmw") and "tomorrow" in only:
            return "tomorrow"
        near = [x for x in difflib.get_close_matches(w, only, 1, .8) if x[0] == w[0]] if len(w) > 5 else []
        return near[0] if near else m[0]
    head = re.sub(r"\b[a-z0-9]+\b", fix, head, flags=re.I)
    head = re.sub(r"\b(what|how|where|who|when|that|it)s\b", lambda m: m[0] if m[1].lower() == "it" else m[1] + "'s", head, flags=re.I)
    return head + sep + tail


DAY = r"(?:right )?now|today|tonight|this (?:morning|afternoon|evening)|(?:the )?day after tomorrow|tomorrow(?: morning| afternoon| evening| night)?|(?:(?:on|this|next) )*(?:" + "|".join(DAYS) + r")|(?:(?:on|over|at|for) )*(?:the|this) weekend|(?:(?:over|for|during) )*(?:the|this) (?:next (?:few|couple of) days|(?:next |rest of the )?week)|next week|(?:in (?:the )?)?(?:next )?(?:few|couple of) days"
HERE = r"(?:(?:in|for|at|around|near) )?(?:our|my|this|the) (?:home ?town|town|city|area|place|house|neighbou?rhood|street|village|location)|(?:(?:over|around|out) )?here|outside|out there|where (?:i|we) (?:live|am|are)|(?:at )?home|locally|local"
FILL = set("the a an what's what is will be like how's how was gonna going to it weather forecast temperature temp for in at of on about do does i we need umbrella jacket coat rain raining rainy snow snowing cold hot warm windy sunny storm stormy cloudy humid freezing wet nice check get show tell give me us look up find see can could you please report update and or any should bring take wear there out looking today's tomorrow's s let know if know right degrees high low expect expected".split())
NOT_NOW = re.compile(r"\b(cause[sd]?|causing|work|works|predict\w*|mean|means|definition|define|app|apps|channel|balloon|station|under the weather|yesterday|last (?:week|night|month|year)|think|thoughts|feel about|favou?rite|love|hate|enjoy|affects?|climate|history|word|say|spell|write|remind|song|movie|anime|game|show called|cpu|laptop|computer|processor|battery|oven|water|in here|just me|you like|do you|room|coffee|tea)\b", re.I)
SKYWORD = r"\b(?:rain(?:ing|y)?|snow(?:ing|y)?|storm(?:y|ing)?|sunny|windy|cloudy|humid|umbrella|jacket|coat|(?:hot|cold|warm|chilly|freezing|nice)(?= (?:outside|out|today|tomorrow|tonight|in |on |this |(?:is|will) it\b)))\b"


def day_name(text):
    """today, tomorrow, monday..., weekend or week"""
    t = (text or "").lower()
    if "day after tomorrow" in t:
        return DAYS[(datetime.date.today().weekday() + 2) % 7]
    if "tomorrow" in t:
        return "tomorrow"
    hit = next((d for d in DAYS if d in t), None)
    return hit or ("weekend" if "weekend" in t else "week" if "week" in t or "days" in t else "today")


def weather_in(t):
    """A weather question in almost any wording: (town, day), or None. Talking about the weather isn't asking for it."""
    if NOT_NOW.search(t) or len(t) > 140:
        return None
    if re.fullmatch(r"(?:what's|what is|how's|how is) it (?:like )?(?:outside|out(?: there)?)[?!. ]*", t, re.I):
        return "", "today"
    named, sky = re.search(r"\b(weather|forecast|temperature)\b", t, re.I), re.search(SKYWORD, t, re.I)
    asks = re.match(r"(?:and |so |ok |okay |hey )?(?:what|how|will|is|does|do|should|can|could|check|get|show|tell|give|look|find|see|any|search|when)\b", t, re.I)
    few = len(t.split()) <= 5
    if not (named and (asks or few or t.endswith("?")) or sky and re.match(r"(?:and |so )?(?:will|is|does|should|do|any|what|how|when)\b", t, re.I)):
        return None
    if named and not asks and re.match(r"(?:i|we|this|that|nice|great|bad|awful|terrible|lovely|good|such|love|crazy)\b", t, re.I):
        return None
    rest = re.sub(r"['\u2019]s\b", "", t.strip("?!. "))
    d = re.search(rf"\b(?:{DAY})\b", rest, re.I)
    day = day_name(d[0]) if d else "today"
    rest = re.sub(rf"\b(?:{DAY})\b", " ", rest, flags=re.I)
    usual = re.search(rf"\b(?:{HERE})\b", rest, re.I)
    if usual:
        return "", day
    m = re.search(r"\b(?:in|for|at|around|near)\s+(?!the\b|a\b)([^?!]{2,60}?)\s*$", " ".join(rest.split()), re.I)
    town = m[1] if m else " ".join(w for w in rest.split() if w.lower().strip(",") not in FILL) if few else ""
    town = " ".join(w for w in town.split() if w.lower() not in ("like", "please", "be", "weather", "forecast", "temperature", "the", "looking"))
    return town.strip(" ,."), day


def weather_wish(town, day):
    a = {"town": town, "day": day}
    if not town and not conf.load()["web"]["town"]:
        return Wish("Get the weather", say="Which town?", slot={"tool": "weather", "args": a, "want": "town"})
    return Wish("Get the weather", [("weather", a)])


ONLINE = r"(?:on(?:line| the (?:web|internet|net)| wikipedia)|using the (?:web|internet))"
def topic_in(t):
    """What to look up, or None. Searches for files and searches in the browser are found before this."""
    g = lambda p: re.fullmatch(p, t.strip("?!. "), re.I)
    m = (g(rf"(?:do|run|make|try|perform)(?: me)? (?:an? |another )?(?:quick |online |web |internet |wikipedia |google |little )*(?:search|look ?up|lookup|research)(?: {ONLINE})?(?: (?:on|for|about|of|into|regarding))?(?: {ONLINE})?(?: for)? (.+?)(?: {ONLINE})?")
         or g(r"(?:do|run) some (?:quick |online )?research(?: (?:on|about|into))? (.+)")
         or g(rf"(?:search|look|check|browse)(?: up)? (?:online|the (?:web|internet|net)|wikipedia|on (?:wikipedia|the (?:web|internet)))(?: (?:for|about|on|and find|to find))? (.+)")
         or g(rf"(?:search|look)(?: up| into)(?: for| about)? (?!my |your |our |this |that )(.+?)(?: {ONLINE})?")
         or g(rf"(?:search|research|look for|find|wikipedia)(?: for| about| me)? (.+?) {ONLINE}")
         or g(r"(?:search|research|wikipedia) (?:for|about|on|up) (.+)")
         or g(r"(?:search|research|wikipedia) (?!paper|history|engine|results?|party|bar\b)((?:(?!\b(?:is|are|was|were|due|my|your)\b)[^ ]+ ?){1,4})")
         or g(rf"look (.{{2,60}}?) up(?: for me)?(?: {ONLINE})?")
         or g(rf"(?:find|get|give|show|look for|search for)(?: me| us)?(?: some| any| more| a few| the)* (?:info|information|facts|details|articles?)(?: {ONLINE})? (?:on|about|for|regarding) (.+?)(?: {ONLINE})?"))
    if not m:
        return None
    topic = re.sub(rf"\s+{ONLINE}$", "", m[1], flags=re.I)
    topic = re.sub(r"^(?:(?:some|any|more|the|a few|information|info|facts|details|articles?|what(?:'s| is| are)|who(?:'s| is)|how) )*(?:(?:on|about|for) )?", "", topic, flags=re.I) or topic
    topic = re.sub(r"\s+(?:facts?|info|information|details)$", "", topic, flags=re.I)
    return name_of(topic) if len(topic) > 1 and topic.lower() not in ("it", "that", "this", "something", "things", "stuff", "anything") else None


def can_i_online(t):
    """"Can you go online?" gets the truth, from the switch itself"""
    if not re.fullmatch(r"(?:(?:can|could|do|are|will) (?:you|karasu) (?:even |actually |able to )*)?(?:(?:go|get|be) online|online|(?:search|browse|access|use|surf|check|look (?:at|on|through|up things on))(?: things| stuff| something)?(?: on| up on)? the (?:web|internet|net)|search (?:online|things|stuff|for (?:things|stuff))|look (?:things|stuff|something) up(?: online)?|have (?:internet|web|online)(?: access)?|have access to the (?:internet|web)|do (?:a |an )?(?:web |online |internet )?(?:search|searches))[?!. ]*", t, re.I):
        return None
    if conf.load()["allow"]["web"]:
        return Wish(say="Yes, I can! I look things up on Wikipedia, check the weather, read you the headlines, and read a page if you give me its address. What would you like to know?", slot={"tool": "lookup", "args": {}, "want": "topic"})
    return Wish(say="I can, but going online is switched off right now. Shall I switch it on? Then what you ask me to look up goes to sites like Wikipedia.", choices=[("Yes, switch it on", "/allow web"), ("Not now", "never mind")])


LIVE = re.compile(r"\b(weather|forecast|headlines|news|latest|current(?:ly)?|right now|price of|score|who won|search|look (?:it |that |this )?up|google|online|wikipedia)\b", re.I)


def follow(text, slot=None, last=None):
    """A message that only makes sense after the one before it: the answer to her question, "and tomorrow?", "what about lobsters?" """
    t = polite(spelled(text))
    if not t or len(t) > 120:
        return None
    if slot and not re.fullmatch(r"(?:no|nope|nah|never ?mind|nothing|cancel|stop|forget it|not now)", t, re.I):
        a, want = dict(slot["args"]), slot["want"]
        if want == "town" and len(t.split()) <= 6 and not re.match(r"(?:what|how|why|who|when|where|which|should|can|could|do|does|is|are|will|tell|show|open|make|set|play|thanks?|ok|okay|hi|hey|hello|lol|yes|yeah|sure|idk|dunno|i (?!am|live)\w+)\b", t, re.I) and not one(t) and re.fullmatch(r"[^\d?!:;]{2,60}(?: \d{5})?", t):
            t = re.sub(r"^(?:(?:it'?s|its|i'?m|i am|i live|we live|we'?re|in|at|for|near|the town (?:is|of)|my town is|our town is|try|um|uh|oh|well) )+", "", t, flags=re.I)
            d = re.search(rf"\b(?:{DAY})\b", t, re.I)
            if d:
                a["day"], t = day_name(d[0]), (t[:d.start()] + t[d.end():])
            if t.strip(" ,"):
                a["town"] = t.strip(" ,")
                return Wish("Get the weather", [("weather", a)], choices=[("Remember this town", f"my town is {a['town']}")])
        if want == "at" and (w := when(re.sub(r"^(?=\d)", "at ", t))):
            return Wish("Set a reminder", [("remind", dict(a, at=w[0]))])
        if want == "topic" and len(t.split()) <= 8 and not one(t):
            return Wish("Look it up", [("lookup", {"topic": name_of(topic_in(t) or t)})])
    if not last:
        return None
    tool, a = last
    m = re.fullmatch(r"(?:(?:and|ok|okay|so|then) )*(?:(?:what|how) about|and|what of)?\s*(.{1,60}?)[?!. ]*", t, re.I)
    joined = re.match(r"(?:and|(?:ok |so )?(?:what|how) about|what of)\b", t, re.I)
    if tool == "weather" and m:
        rest = m[1]
        d = re.search(rf"\b(?:{DAY})\b", rest, re.I)
        town = re.sub(r"^(?:in|for|at)\s+", "", (rest[:d.start()] + rest[d.end():] if d else rest).strip(" ,"), flags=re.I).strip(" ,")
        if d and (not town or joined) or joined and town and len(town.split()) <= 4 and re.search(r"\b(?:in|for|at)\b", rest):
            return Wish("Get the weather", [("weather", {"town": town or a.get("town", ""), "day": day_name(d[0]) if d else a.get("day", "today")})])
    if tool == "lookup" and joined and m and 0 < len(m[1].split()) <= 5 and not re.match(r"(?:you|me|us|we|i|that|this|it)\b", m[1], re.I):
        return Wish("Look it up", [("lookup", {"topic": name_of(m[1])})])
    return None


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
            what = re.sub(r"^(?:[ ,]*(?:to|that|about|for)\b)+", "", " ".join(m[1].split()), flags=re.I).strip(" ,.")
            return Wish(say="Sure! When should I remind you?" + ("" if what else " For example: remind me tomorrow at 8 to call grandma."), slot={"tool": "remind", "args": {"text": what}, "want": "at"} if what else None)
        what = re.sub(r"^(?:[ ,]*(?:to|that|about|for)\b)+", "", " ".join(w[1].split()), flags=re.I).strip(" ,.")
        return W("Set a reminder", ("remind", {"text": what or "you asked me to remind you", "at": w[0]}))
    if g(r"(?:what are|show|list)(?: me)?(?: my| all)* (?:reminders|alarms|timers)|(?:my )?reminders"):
        return W("List reminders", ("list_reminders", {}))
    if m := g(r"(?:cancel|delete|remove|clear|stop) (?:my |the )?(all )?(?:my )?(?:reminder|alarm|timer)s?(?: (?:number )?(\d+))?"):
        return W("Cancel a reminder", ("cancel_reminder", {"which": "all" if m[1] or "s" == t[-1:] and not m[2] else m[2] or "1"}))
    # programs
    if m := g(r"(?:open|start|launch) (?:the |my )?(?:firefox|browser|web browser|chromium) and (?:search|look)(?: for| up)? (.+)") or g(r"(?:search|google|look up|look for)(?: the (?:web|internet))?(?: for)? (.+?) (?:in|on|with|using) (?:the |my )?(?:browser|firefox|google)") or g(r"google (.+)"):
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
    if g(r"(?:what(?:'s| is| are)(?: in)? (?:the )?(?:latest |today's |current )?(?:news|headlines)(?: today)?|(?:show|read|get|tell)(?: me)?(?: the)?(?: latest| today's)? (?:news|headlines)|news|headlines|any news)"):
        return W("Read the headlines", ("news", {}))
    if m := g(r"(summari[sz]e|read)(?: me)?(?: the)?(?: page| article| website| site)?(?: at)? ((?:https?://)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?)"):
        if "://" in m[2] or not re.search(r"\.(txt|md|pdf|odt|docx?|png|jpe?g)$", m[2], re.I):
            return W("Read a page", ("read_page", {"address": m[2]}), read="summary" if m[1].lower().startswith("summ") else "")
    if m := g(r"(?:(?:set |change )?my (?:usual |home )?town (?:is|to)|remember my town as|set (?:my |the )?town to) (.{2,60})"):
        return W("Remember your town", ("set_town", {"town": name_of(m[1])}))
    # numbers
    if m := g(r"(?:convert |what(?:'s| is) |how much is |how many \w+ (?:is|are) )?(-?[\d.,]+) ?(°?[a-z/]+) (?:in|to|into|as) (°?[a-z/]+)"):
        try:
            r = tools.convert(float(m[1].replace(",", "")), m[2], m[3])
        except ValueError:
            r = None
        if r:
            return Wish(say=f"{m[1]} {m[2]} is {r}.")
    if (w := can_i_online(t)):
        return w
    if (w := weather_in(t)):
        return weather_wish(*w)
    if (q := topic_in(t)):
        return W("Look it up", ("lookup", {"topic": q}))
    r = tools.calculate(re.sub(r"^(?:what(?:'s| is)|calculate|compute|how much is|solve)\s+", "", t, flags=re.I))
    if r:
        return Wish(say=f"That's {r}.")
    if g(r"(?:can|could) (?:this|my) (?:computer|laptop) run (?:an? |its own |a local )?(?:ai|llm|language model|local ai).*|(?:which|what) (?:ai|model)s? (?:fits?|can i run).*"):
        return Wish(say=tools.advice())
    return None


def plan(text):
    """A Wish for this text, or None. "Do this and then that" becomes several steps if every part is understood."""
    t = polite(spelled(text, ("tomorrow",)))
    if not t or len(t) > 400:
        return None
    return planned(t) or planned(polite(spelled(text)))


def planned(t):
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


# ---- she never passes a guess off as something she looked up or did ----
SKYTALK = re.compile(r"\b(weather|forecast|temperature|rain|snow|storm|sunny|umbrella)\w*\b", re.I)
CLAIMS = re.compile(r"\bI(?:'ve| have)?(?: just| already| went ahead and| quickly)* (?:looked (?:it|that|this|them|up|online|on)\b(?! forward)|searched|googled|browsed|checked (?:online|the (?:web|internet|news|weather|forecast))|pulled up|found (?:an? |some |several )?(?:articles?|results?|websites?|pages?)|read (?:online|an article))|\b(?:the |my )?(?:search results?|web results?|latest headlines|forecast) (?:show|say|suggest|call|mention|is|are|look)s?\b|\baccording to (?:the |my |a )?(?:forecast|weather|news|web|internet|wikipedia|search|article|website|latest)|\bsources?: ?(?:https?:|www\.|\w+\.(?:com|org|net))|\b(?:system|karasuos|it) (?:pulls|pulled|is pulling|fetche[sd]) (?:up )?(?:the |your |that )?(?:data|weather|forecast|info)", re.I)
SKYCLAIM = re.compile(r"-?\d{1,3} ?(?:\u00b0|degrees?\b|[FC]\b)|\b(?:high|low)s? (?:of|around|near|in the)\b|\b\d{1,3} ?(?:%|percent)|\b(?:it's|it is|it'll|it will|there'll|there will|looks like|looking|going to|gonna|expect\w*|should be|supposed to)\b[^.?!]{0,40}\b(?:clear|sunny|rain\w*|snow\w*|cloud\w*|storm\w*|shower\w*|windy|chilly|warm|cold|hot|mild|drizzl\w*)\b", re.I)
DID = re.compile(r"\bI(?:'ve| have)?(?: just| already| went ahead and)* (?:created|opened|installed|deleted|removed|moved|renamed|downloaded|closed|saved|scheduled|set (?:up )?(?:an?|your|the) (?:reminder|alarm|timer|volume))\b(?! up to)", re.I)


def invented(reply, question, history=()):
    """What an AI's reply pretends to have looked up or done: "web", "weather", "done", or "". Nothing it says was looked up:
    real results come from tools.py and never pass through here. Words the person used themselves are fine to repeat."""
    near = " ".join([question] + [m["content"] for m in list(history)[-6:]])
    if CLAIMS.search(reply):
        return "weather" if SKYTALK.search(question) else "web"
    if DID.search(reply) and not DID.search(question):
        return "done"
    asked = " ".join([question] + [m["content"] for m in list(history)[-4:] if m["role"] == "user"])
    if SKYTALK.search(asked) and not re.search(r"\b(?:laptop|computer|pc|cpu|processor|fan|fever|oven|heater)\b", asked, re.I):
        real = any("open-meteo.com" in m["content"] for m in list(history)[-6:])
        wants = weather_in(polite(spelled(question))) or re.search(r"\b(?:weather|forecast)\b", question, re.I)
        for m in SKYCLAIM.finditer(reply):
            number = re.search(r"\d+", m[0])
            if number and number[0] not in near or not number and wants and not real:
                return "weather"
    return ""


CALL = re.compile(r"\s*(?:\[\w+\]\s*)?\[(look ?up|search|weather|news)(?: ?: ?([^\]\n]{0,120}))?\]", re.I)


def called(reply):
    """Her AI asked for a real lookup by writing [look up: crabs] or [weather: town, day]"""
    m = CALL.match(reply)
    if not m:
        return None
    kind, what = m[1].lower(), name_of(m[2] or "")
    if kind == "news":
        return Wish("Read the headlines", [("news", {})])
    if kind == "weather":
        return weather_wish(*(weather_in(f"weather in {what}" if what and not re.match(rf"(?:{DAY})\b", what, re.I) else f"weather {what}") or ("", "today")))
    return Wish("Look it up", [("lookup", {"topic": what})]) if len(what) > 1 else None
