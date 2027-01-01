"""Looking things up online. Off until you turn it on in settings.

Only plain requests to public addresses, with no cookies and no account. What comes back is text to read:
it is never run, and nothing in it can make Karasu do something.
"""
import datetime, html, html.parser, ipaddress, json, re, socket, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

import conf
from tools import Trouble, tool

AGENT = "KarasuOS/0.6.1 (https://github.com/rednecktanuki/KarasuOS)"
MOST = 2_000_000
SKY = {0: "clear sky", 1: "mostly clear", 2: "some clouds", 3: "cloudy", 45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
       71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "heavy snow showers", 95: "a thunderstorm", 96: "a thunderstorm with hail", 99: "a thunderstorm with hail"}


def public(url):
    """Refuse anything that isn't an ordinary public website, such as your router or this computer"""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" and u.scheme != "http" or not u.hostname or u.username or u.port not in (None, 80, 443):
        raise Trouble("I only read ordinary web addresses.")
    try:
        for i in socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM):
            if not ipaddress.ip_address(i[4][0].split("%")[0]).is_global:
                raise Trouble("That address is inside a private network, so I won't open it.")
    except OSError:
        raise Trouble(f"I can't reach {u.hostname}. Is the network on?") from None
    return url


class Careful(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new):
        public(new)
        return super().redirect_request(req, fp, code, msg, headers, new)


def get(job, url, kinds=("text/", "json", "xml")):
    job.check()
    req = urllib.request.Request(public(url), headers={"User-Agent": AGENT, "Accept-Language": "en"})
    try:
        with urllib.request.build_opener(Careful).open(req, timeout=15) as r:
            kind = r.headers.get("Content-Type", "")
            if not any(k in kind for k in kinds):
                raise Trouble("That isn't a page I can read.")
            raw = r.read(MOST)
            job.check()
            return raw.decode(r.headers.get_content_charset() or "utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        raise Trouble(f"The site answered with error {e.code}.") from None
    except (OSError, ValueError) as e:
        raise Trouble(f"I couldn't reach {urllib.parse.urlsplit(url).hostname}.") from e


def data(job, url, **q):
    try:
        return json.loads(get(job, url + "?" + urllib.parse.urlencode(q))[0])
    except ValueError:
        raise Trouble("The answer made no sense to me.") from None


DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


def which_days(day, dates):
    """The places in the forecast that a day stands for. A day it doesn't cover is an error, never a guess."""
    day, week = (day or "today").strip().lower(), [datetime.date.fromisoformat(d) for d in dates]
    if day in ("today", "now", "tonight"):
        return [0]
    if day == "tomorrow":
        return [1]
    if day in ("week", "this week", "next days"):
        return list(range(len(week)))
    if day in ("weekend", "this weekend"):
        return [i for i, d in enumerate(week) if d.weekday() >= 5][:2 if week[0].weekday() != 6 else 1]
    hit = [i for i, d in enumerate(week) if DAYS[d.weekday()] == day or d.isoformat() == day]
    if not hit:
        raise Trouble("I can only see today and the next six days.")
    return hit[:1]


@tool("web", "Get the weather", town="town, or empty for the usual one", day="today, tomorrow, a weekday, weekend or week")
def weather(job, town="", day="today"):
    s = conf.load()
    town = town or s["web"]["town"]
    if not town:
        raise Trouble("Which town? You can also set your usual one in KarasuOS Settings, under Abilities.")
    # "Springfield, Illinois": the service only knows the first part, so the rest picks among its answers
    name, _, region = (x.strip() for x in town.partition(","))
    found = data(job, "https://geocoding-api.open-meteo.com/v1/search", name=name, count=10).get("results")
    if not found and " " in name and not region:
        name, _, region = name.rpartition(" ")
        found = data(job, "https://geocoding-api.open-meteo.com/v1/search", name=name, count=10).get("results")
        found = [p for p in found or [] if near(p, region)]
    if not found:
        raise Trouble(f"I can't find a town called {town}.")
    if region:
        fits = [p for p in found if near(p, region)]
        if not fits:
            raise Trouble(f"I found {name}, but not in {region}.")
        found = fits
    p, f = found[0], s["web"]["fahrenheit"]
    w = data(job, "https://api.open-meteo.com/v1/forecast", latitude=round(p["latitude"], 2), longitude=round(p["longitude"], 2), timezone="auto", forecast_days=7, current="temperature_2m,weather_code",
             daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", temperature_unit="fahrenheit" if f else "celsius")
    try:
        d, u = w["daily"], "\u00b0F" if f else "\u00b0C"
        where = ", ".join(x for x in (p["name"], p.get("admin1"), p.get("country_code")) if x)
        rows, wet = [], 0
        days = which_days(day, d["time"])
        for i in days:
            lo, hi, rain = round(d["temperature_2m_min"][i]), round(d["temperature_2m_max"][i]), d["precipitation_probability_max"][i] or 0
            wet = max(wet, rain)
            when = ("Today", "Tomorrow")[i] if i < 2 else datetime.date.fromisoformat(d["time"][i]).strftime("%A")
            sky = SKY.get(d["weather_code"][i], "changing skies")
            rows.append(f"{when}: {sky}, {lo} to {hi}{u}, {rain}% chance of rain.")
        now = f"Right now it's {round(w['current']['temperature_2m'])}{u}, {SKY.get(w['current']['weather_code'], 'changing skies')}. " if days == [0] else ""
        tip = " Take an umbrella!" if wet >= 50 and len(days) == 1 else ""
        return f"{where}: {now}{rows[0]}{tip}\nSource: open-meteo.com" if len(rows) == 1 else f"{where}:\n" + "\n".join(rows) + "\nSource: open-meteo.com"
    except (KeyError, IndexError, TypeError, ValueError):
        raise Trouble("The weather service sent something I can't read.") from None


STATES = dict(zip("al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split(),
    "Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming".split(",")))


def near(place, region):
    """Does this place lie in that state or country?"""
    r = region.lower().replace(".", "").split(",")[0].strip()
    names = [str(place.get(k) or "").lower() for k in ("admin1", "admin2", "country", "country_code")]
    return r in names or STATES.get(r, "-").lower() in names or r in ("usa", "us", "united states") and place.get("country_code") == "US" or r == "uk" and place.get("country_code") == "GB"


@tool("web", "Remember your usual town", town="town")
def set_town(job, town):
    s = conf.load()
    s["web"]["town"] = town.strip()[:80]
    conf.save(s)
    if conf.load()["web"]["town"] != town.strip()[:80]:
        raise Trouble("I couldn't save it.")
    return f"Okay, {town.strip()} is your usual town now. It's only saved on this computer."


def short(text, most=330):
    """The first two sentences, or three short ones, without pronunciation and other brackets"""
    while re.search(r"\([^()]*\)", text):
        text = re.sub(r"\s*\([^()]*\)", "", text)
    text = re.sub(r"\s+([,.;])", r"\1", " ".join(text.split()))
    out = ""
    for n, s in enumerate(re.split(r"(?<=[a-z0-9\"'\u201d)][.!?])\s+(?=[A-Z\"\u201c])", text)):
        if n and (n >= 3 or len(out) + len(s) > most or n == 2 and len(out) > 220):
            break
        out += (" " if out else "") + s
    return out if len(out) <= 600 else out[:590].rsplit(" ", 1)[0] + "..."


@tool("web", "Look something up on Wikipedia", topic="what to look up")
def lookup(job, topic):
    q = data(job, "https://en.wikipedia.org/w/api.php", action="query", format="json", generator="search", gsrsearch=topic, gsrlimit=1, prop="extracts|info", exintro=1, explaintext=1, inprop="url")
    pages = list((q.get("query") or {}).get("pages", {}).values())
    if not pages or not (pages[0].get("extract") or "").strip():
        raise Trouble(f"Wikipedia has nothing clear on {topic}.")
    p = pages[0]
    whole, brief, url = p["extract"].strip()[:6000], short(p["extract"].strip()), p.get("fullurl", "https://en.wikipedia.org")
    job.topic = p["title"]
    if len(whole) > len(brief) + 80:
        job.more = f"{p['title']}\n\n{whole}\n\nSource: {url}"
    return f"{brief}\nSource: {url}"


@tool("web", "Read the news headlines")
def news(job):
    url = conf.load()["web"]["news"]
    text, _ = get(job, url)
    if "<!DOCTYPE" in text[:2000].upper() and "<!ENTITY" in text.upper():
        raise Trouble("That news feed isn't safe to read.")
    try:
        items = ET.fromstring(text).findall(".//item")[:6]
    except ET.ParseError:
        raise Trouble("I can't read that news feed.") from None
    rows = [f"- {html.unescape(i.findtext('title') or '').strip()}\n  {(i.findtext('link') or '').split('?')[0].strip()}" for i in items if i.findtext("title")]
    if not rows:
        raise Trouble("There were no headlines in the feed.")
    return f"Headlines, {datetime.datetime.now():%H:%M}:\n" + "\n".join(rows) + f"\nSource: {urllib.parse.urlsplit(url).hostname}"


class Words(html.parser.HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "form", "head", "template", "aside"}

    def __init__(self):
        super().__init__()
        self.out, self.deep, self.title, self.in_title = [], 0, "", False

    def handle_starttag(self, t, _a):
        self.in_title = t == "title" or self.in_title and t != "title"
        self.deep += t in self.SKIP
        if t in ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div"):
            self.out.append("\n")

    def handle_endtag(self, t):
        if t == "title":
            self.in_title = False
        if t in self.SKIP and self.deep:
            self.deep -= 1

    def handle_data(self, d):
        if self.in_title:
            self.title += d
        elif not self.deep:
            self.out.append(d)


def readable(page):
    w = Words()
    w.feed(page)
    lines = [" ".join(l.split()) for l in "".join(w.out).split("\n")]
    return " ".join(w.title.split()), "\n".join(l for l in lines if len(l) > 25)


@tool("web", "Read a web page", address="web address")
def read_page(job, address):
    text, where = get(job, address if "://" in address else "https://" + address)
    title, body = readable(text)
    if len(body) < 80:
        raise Trouble("There's not enough text on that page for me to read. It may need a real browser.")
    job.page = (title, body[:12_000], where)
    return f"{title}\n{body[:700]}{'...' if len(body) > 700 else ''}\nSource: {where}"
