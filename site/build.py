#!/usr/bin/env python3
"""Builds the website into ../docs, which GitHub Pages serves. Python 3 only, nothing to install.

  build.py            build
  build.py OUT-FOLDER build somewhere else
Pages are in pages/. Each starts with "key: value" lines, then a line with ---, then HTML.
In a page: {{root}} is the way back to the front page, {{repo}} the source address,
{{shot NAME|ALT}} a screenshot, {{include release}} and friends the parts made from releases.json.
"""
import hashlib, html, json, re, shutil, sys
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else R.parent / "docs"
S = json.loads((R / "site.json").read_text()); ALL = json.loads((R / "releases.json").read_text())["releases"]
# The pages offer the newest release that is really out. A newer one in testing is only mentioned.
REL = [r for r in ALL if r["published"]] or ALL
E = lambda v: html.escape(str(v))
NAV = [("", "Home"), ("download/", "Download"), ("discover/", "Discover"), ("documentation/", "Documentation"), ("community/", "Community"), ("about/", "About")]
FOOT = [("Get it", [("download/", "Download"), ("installation/", "Installation"), ("documentation/", "Documentation"), ("ai/", "Karasu AI for Windows"), ("security/", "Security")]),
        ("Look around", [("discover/", "Discover"), ("screenshots/", "Screenshots"), ("preview/", "Desktop preview"), ("karasu/", "Meet Karasu")]),
        ("The project", [("development/", "Development"), ("community/", "Community"), ("about/", "About")]),
        ("Small print", [("legal/", "Legal"), ("privacy/", "Privacy"), ("legal/#attribution", "Attribution")])]


def size(n):
    return f"{n / 1e9:.2f} GB ({n:,} bytes)" if n else "Known once the image is final"


def shot(name, alt, root, cls="", lazy=True, sizes="(max-width: 720px) 94vw, 720px", link=True):
    w, h = Image.open(R / f"assets/img/shot-{name}.webp").size
    img = (f'<img src="{root}assets/img/shot-{name}-720.webp" srcset="{root}assets/img/shot-{name}-720.webp 720w, {root}assets/img/shot-{name}.webp {w}w" '
           f'sizes="{sizes}" width="{w}" height="{h}" alt="{E(alt)}"{" loading=lazy" if lazy else ""} decoding="async">')
    return f'<a class="shot {cls}" href="{root}assets/img/shot-{name}.webp">{img}</a>' if link else f'<span class="shot {cls}">{img}</span>'


def release(r, root):
    rows = [("Version", f'{r["version"]} {r["channel"]}'), ("Name", r["name"]), ("Released", r["date"] or "Not yet"), ("For", r["architecture"]), ("File", r["file"]),
            ("Size", size(r["size_bytes"])), ("Starts on", r["boot_modes"]), ("Secure Boot", r["secure_boot"])]
    return '<dl class="facts">' + "".join(f"<div><dt>{a}</dt><dd>{E(b)}</dd></div>" for a, b in rows) + "</dl>"


def part(name, root):
    r = REL[0]; live = r["published"]
    lis = lambda v: "<ul>" + "".join(f"<li>{E(x)}</li>" for x in v) + "</ul>"
    if name == "status":
        return (f'<p class="status"><strong>{E(r["version"])} {E(r["channel"])}</strong> came out on {E(r["date"])}.</p>' if live else
                f'<p class="status"><strong>{E(r["version"])} {E(r["channel"])} is still being tested.</strong> There is nothing to download yet.</p>')
    if name == "release":
        return release(r, root)
    if name == "get":
        if live:
            sig = f' and <a href="{E(r["signature_url"])}">signature</a>' if r["signature_url"] else ""
            return (f'<p><a class="jelly" href="{E(r["download_url"])}" rel="noopener">{DL}Download KarasuOS {E(r["version"])}</a></p>'
                    f'<p class="fine">The file is kept on GitHub Releases, next to the source code, so this button leaves our site. {size(r["size_bytes"])}. '
                    f'The <a href="{E(r["source_url"])}">source code</a>{sig} is there too. No account needed.</p>'
                    f'<div class="sum"><label for="sha">SHA-256 checksum</label><input id="sha" readonly value="{E(r["sha256"])}"><button type="button" class="chip" data-copy="sha" hidden>Copy checksum</button></div>')
        return (f'<div class="notyet"><h2>The first alpha isn\'t out yet</h2><p>{E(r["name"])} ({E(r["version"])}) is being tested. The button will be here when the image has passed '
                'its tests and its <a href="#before">release checks</a>. Until then, any file calling itself KarasuOS did not come from us.</p>'
                f'<p><a class="chip" href="{root}preview/">Try the desktop preview</a> <a class="chip" href="{S["repo"]}">See the source code</a></p></div>')
    if name == "notes":
        return f"<h3>What's new</h3>{lis(r['notes'])}<h3>Known problems</h3>{lis(r['known_issues'])}"
    if name == "archive":
        old = [x for x in REL[1:] if x["published"]]
        if not old: return "<p>There are no earlier public releases. Older ones will be listed here with their checksums.</p>"
        return "<ul>" + "".join(f'<li><a href="{E(x["download_url"])}">{E(x["version"])} {E(x["channel"])}</a>, {E(x["date"])}. SHA-256: <code>{E(x["sha256"])}</code></li>' for x in old) + "</ul>"
    if name == "signature":
        if not r["signature_url"]:
            return "<p>A checksum can't show who made the file. A signature can. This version isn't signed yet, so only download it from the button on this page.</p>"
        f = E(r["file"])
        return ("<p>A checksum can't show who made the file. A signature can. Get the <code>.sha256</code>, <code>.sha256.sig</code> and <code>release-signers</code> files from the "
                f'<a href="{S["repo"]}/releases">release page</a>, then, in a terminal or the Windows Command Prompt:</p><pre tabindex="0"><code>ssh-keygen -Y verify -f release-signers -I karasuos -n karasuos -s {f}.sha256.sig &lt; {f}.sha256</code></pre>'
                "<p>It should say <em>Good \"karasuos\" signature</em>. Then compare the checksum as above.</p>")
    if name == "next":
        if ALL[0] is r: return ""
        return (f'<p class="status">This page describes <strong>{E(ALL[0]["version"])}</strong>, which is still being tested. '
                f'The <a href="{root}download/">download</a> is {E(r["version"])}, which doesn\'t have all of this yet.</p>')
    if name == "file":
        return E(r["file"])
    raise SystemExit(f"unknown part: {name}")


DL = '<svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true"><path fill="currentColor" d="M13 3h6v11h6l-9 9-9-9h6z"/><path fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" d="M4 22v6h24v-6"/></svg>'


def page(src):
    head, body = src.read_text(encoding="utf-8").split("\n---\n", 1)
    m = dict(l.split(": ", 1) for l in head.splitlines() if ": " in l)
    path = m["path"].strip("/") + "/" if m["path"] != "/" else ""
    gone = path == "404/"
    root = S["base"] if gone else "../" * path.count("/") or "./"
    body = re.sub(r"\{\{shot ([\w-]+)\|([^|}]+)(?:\|(\w+))?\}\}", lambda x: shot(x[1], x[2], root, x[3] or ""), body)
    body = re.sub(r"\{\{include (\w+)\}\}", lambda x: part(x[1], root), body)
    here = "" if gone else path
    link = lambda p, t: f'<a href="{root}{p}"{" aria-current=page" if p == here and not gone else ""}>{t}</a>'
    nav = "".join(f"<li>{link(p, t)}</li>" for p, t in NAV)
    foot = "".join(f'<div><h2>{t}</h2><ul>{"".join(f"<li>{link(p, x)}</li>" for p, x in l)}</ul></div>' for t, l in FOOT)
    title = m["title"] if path == "" else f'{m["title"]} - {S["name"]}'
    url = S["url"] + here
    data = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url, "description": m["description"], "isPartOf": {"@type": "WebSite", "name": S["name"], "url": S["url"]}}
    if path == "":
        data = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": S["name"], "alternateName": "カラスOS", "applicationCategory": "OperatingSystem", "operatingSystem": "Linux", "url": url,
                "description": m["description"], "softwareVersion": f'{REL[0]["version"]} {REL[0]["channel"]}', "releaseNotes": S["url"] + "download/", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
    lead = m.get("lead", "")
    band = "" if path == "" else f'<div class="band"><div class="wrap"><h1>{m["heading"]}</h1>{f"<p>{lead}</p>" if lead else ""}</div></div>'
    css, js = f"assets/style.css?v={VER}", f"assets/karasu.js?v={VER}"
    t = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(m['description'])}">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self' '{{ld}}'; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
{'<meta name="robots" content="noindex">' if gone else f'<link rel="canonical" href="{url}">'}
<meta property="og:type" content="website"><meta property="og:site_name" content="{S['name']}"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(m['description'])}"><meta property="og:url" content="{url}"><meta property="og:image" content="{S['url']}assets/img/social.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Karasu-chan in front of a blue sea, with the words KarasuOS, make computing personal again">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#06206e">
<link rel="icon" href="{root}assets/img/logo.svg" type="image/svg+xml"><link rel="icon" href="{root}assets/img/icon-32.png" sizes="32x32"><link rel="apple-touch-icon" href="{root}assets/img/icon-180.png">
<link rel="preload" href="{root}assets/fonts/nunito-sans.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}{css}">
<script type="application/ld+json">{{json}}</script>
<script src="{root}{js}" defer></script>
</head>
<body class="{'home' if path == '' else 'inner'}" data-root="{root}" data-page="{m.get('karasu', here.strip('/') or 'home')}">
<a class="skip" href="#main">Skip to the content</a>
<header class="bar"><div class="wrap">
<a class="brand" href="{root}"{' aria-current="page"' if path == '' else ''}><img src="{root}assets/img/logo.svg" alt="" width="44" height="44">KarasuOS</a>
<nav aria-label="Main" class="wide"><ul>{nav}</ul></nav>
<details class="menu"><summary>Menu</summary><nav aria-label="Main, small screen"><ul>{nav}</ul></nav></details>
</div></header>
<main id="main">
{band}{body}
</main>
<footer><div class="wrap"><div class="cols">{foot}</div>
<p>KarasuOS is an independent project by {S['project']}. It is built from Void Linux packages and is not part of, or endorsed by, the Void Linux project. Linux&reg; is a registered trademark of Linus Torvalds.</p></div></footer>
</body>
</html>
"""
    js_ld = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    import base64
    t = t.replace("{json}", js_ld).replace("{ld}", "sha256-" + base64.b64encode(hashlib.sha256(js_ld.encode()).digest()).decode())
    t = t.replace("{{root}}", root).replace("{{repo}}", S["repo"]).replace("{{dl}}", DL).replace("{{zipsum}}", (R / "files/KarasuAI-Windows.zip.sha256").read_text().split()[0])
    if "{{" in t: raise SystemExit(f"{src.name}: something was not filled in: {t[t.index('{{'):][:60]}")
    out = OUT / ("404.html" if gone else path + "index.html"); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(t, encoding="utf-8")
    return None if gone else here


VER = hashlib.sha256(b"".join(f.read_bytes() for f in sorted((R / "assets").glob("*.*")))).hexdigest()[:8]
if OUT.exists(): shutil.rmtree(OUT)
shutil.copytree(R / "assets", OUT / "assets", ignore=shutil.ignore_patterns("*.ttf")); shutil.copytree(R / "files", OUT / "files")
(OUT / ".nojekyll").write_text("")
paths = [p for p in (page(f) for f in sorted((R / "pages").glob("*.html"))) if p is not None]
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{S['url']}{p}</loc></url>\n" for p in sorted(paths)) + "</urlset>\n")
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {S['url']}sitemap.xml\n")
shutil.copy(R / "releases.json", OUT / "releases.json")
print(f"{len(paths) + 1} pages in {OUT}")
