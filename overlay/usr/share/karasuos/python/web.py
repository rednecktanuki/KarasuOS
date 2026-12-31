"""Looking things up online. Off until you turn it on in settings.

Only plain requests to public addresses, with no cookies and no account. What comes back is text to read:
it is never run, and nothing in it can make Karasu do something.
"""
import datetime, html, html.parser, ipaddress, json, re, socket, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

import conf
from tools import Trouble, tool

AGENT = "KarasuOS/0.6 (https://github.com/rednecktanuki/KarasuOS)"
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


@tool("web", "Get the weather", town="town, or empty for the usual one", day="today or tomorrow")
def weather(job, town="", day="today"):
    s = conf.load()
    town = town or s["web"]["town"]
    if not town:
        raise Trouble("Which town? You can also set your usual one in KarasuOS Settings, under Abilities.")
    found = data(job, "https://geocoding-api.open-meteo.com/v1/search", name=town, count=1).get("results")
    if not found:
        raise Trouble(f"I can't find a town called {town}.")
    p, f = found[0], s["web"]["fahrenheit"]
    w = data(job, "https://api.open-meteo.com/v1/forecast", latitude=round(p["latitude"], 2), longitude=round(p["longitude"], 2), timezone="auto", forecast_days=2, current="temperature_2m,weather_code",
             daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", temperature_unit="fahrenheit" if f else "celsius")
    try:
        i, d, u = 1 if day == "tomorrow" else 0, w["daily"], "°F" if f else "°C"
        lo, hi, rain = round(d["temperature_2m_min"][i]), round(d["temperature_2m_max"][i]), d["precipitation_probability_max"][i]
        where = ", ".join(x for x in (p["name"], p.get("admin1"), p.get("country_code")) if x)
        now = f"It's {round(w['current']['temperature_2m'])}{u} right now with {SKY.get(w['current']['weather_code'], 'changing skies')}. " if not i else ""
        tip = " Take an umbrella!" if (rain or 0) >= 50 else ""
        return f"{where}: {now}{'Tomorrow' if i else 'Today'} looks like {SKY.get(d['weather_code'][i], 'changing skies')}, {lo} to {hi}{u}, with a {rain or 0}% chance of rain.{tip}\nSource: open-meteo.com"
    except (KeyError, IndexError, TypeError):
        raise Trouble("The weather service sent something I can't read.") from None


@tool("web", "Look something up on Wikipedia", topic="what to look up")
def lookup(job, topic):
    q = data(job, "https://en.wikipedia.org/w/api.php", action="query", format="json", generator="search", gsrsearch=topic, gsrlimit=1, prop="extracts|info", exintro=1, explaintext=1, exsentences=4, inprop="url")
    pages = list((q.get("query") or {}).get("pages", {}).values())
    if not pages or not pages[0].get("extract"):
        raise Trouble(f"Wikipedia has nothing clear on {topic}.")
    return f"{pages[0]['title']}: {pages[0]['extract'].strip()[:900]}\nSource: {pages[0].get('fullurl', 'en.wikipedia.org')}"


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
