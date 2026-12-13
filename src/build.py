#!/usr/bin/env python3
"""Baut die Website aus src/ in einen Zielordner.

    python3 src/build.py vorschau   -> ./vorschau  (mit Vorschau-Hinweis, noindex)
    python3 src/build.py live       -> ./live      (echte Seite, mit Sitemap)
"""
import html, json, re, shutil, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
SITE = "https://lets-try.it"
TAG = "letstryit00a-21"
STAND = "13.12.2026"

target = sys.argv[1] if len(sys.argv) > 1 else "vorschau"
assert target in ("vorschau", "live")
OUT = ROOT / target
PREVIEW = target == "vorschau"
BASE_URL = SITE + ("/vorschau" if PREVIEW else "")


def amazon_search(q):
    from urllib.parse import quote_plus
    return f"https://www.amazon.de/s?k={quote_plus(q)}&tag={TAG}"


# ---------------------------------------------------------------- Strom-Daten
# Richtwerte: durchschnittliche Leistung im Betrieb und typische Nutzung.
# Geräte mit Thermostat laufen nicht dauerhaft mit voller Typenschild-Leistung.
STROM_PRESETS = [
    dict(id="eigen", name="Eigenes Gerät", w=100, min=60, days=7, tip=""),
    dict(id="wasserkocher", name="Wasserkocher", w=2000, min=10, days=7,
         tip="Nur so viel Wasser kochen, wie du brauchst. Jeder Liter zu viel kostet jedes Mal mit."),
    dict(id="fritteuse", name="Heißluftfritteuse", w=1200, min=30, days=4,
         tip="Für kleine Portionen meist sparsamer als der Backofen, weil weniger Raum aufgeheizt wird."),
    dict(id="backofen", name="Backofen (Umluft)", w=1000, min=45, days=3,
         tip="Vorheizen ist bei den meisten Gerichten unnötig, und die letzten Minuten schafft oft die Restwärme."),
    dict(id="kuehlschrank", name="Kühlschrank", w=17, min=1440, days=7,
         tip="7 °C im Kühlschrank reichen. Jedes Grad kälter kostet zusätzlich Strom."),
    dict(id="waschmaschine", name="Waschmaschine (1 Std. pro Waschgang)", w=800, min=60, days=3,
         tip="Niedrigere Temperaturen sparen am meisten: Für normal verschmutzte Wäsche reichen meist 30 bis 40 °C."),
    dict(id="trockner", name="Wäschetrockner (Wärmepumpe)", w=700, min=120, days=2,
         tip="Gut geschleuderte Wäsche trocknet deutlich schneller und braucht weniger Strom."),
    dict(id="tv", name="Fernseher (55 Zoll, LED)", w=80, min=240, days=7,
         tip="Energiesparmodus und etwas weniger Helligkeit merkt man kaum, den Strom schon."),
    dict(id="konsole", name="Spielkonsole (aktuelle Generation)", w=200, min=120, days=7,
         tip="Den Ruhemodus mit Internetverbindung ausschalten, wenn du nachts keine Downloads brauchst."),
    dict(id="gamingpc", name="Gaming-PC", w=350, min=180, days=7,
         tip="Zum Surfen und für Büroarbeit ist ein Laptop um ein Vielfaches sparsamer."),
    dict(id="laptop", name="Laptop", w=45, min=360, days=5, tip=""),
    dict(id="router", name="WLAN-Router", w=10, min=1440, days=7,
         tip="Viele Router können das WLAN nachts automatisch abschalten."),
    dict(id="heizluefter", name="Heizlüfter", w=2000, min=120, days=5,
         tip="Heizlüfter gehören zu den teuersten Arten zu heizen. Nur kurz und gezielt nutzen."),
    dict(id="foehn", name="Föhn", w=1800, min=10, days=7, tip=""),
    dict(id="led", name="LED-Lampe", w=8, min=300, days=7,
         tip="Eine alte 60-Watt-Glühbirne braucht für ähnlich viel Licht rund siebenmal so viel Strom."),
]
PREIS_CT = 37

# ---------------------------------------------------------------- Themen & Werkzeuge
THEMEN = [
    dict(id="strom", name="Strom sparen", icon="⚡", url="strom/",
         text="Was kosten deine Geräte wirklich, und wo lohnt sich Sparen?"),
    dict(id="einkaufen", name="Clever einkaufen", icon="🛒", url=None,
         text="Echte Rabatte erkennen, Grundpreise vergleichen, nicht reinfallen."),
    dict(id="geschenke", name="Geschenke", icon="🎁", url=None,
         text="Passende Ideen finden, ohne stundenlang zu suchen."),
]
WERKZEUGE = [
    dict(thema="strom", name="Stromkosten-Rechner", icon="⚡", url="strom/stromkosten-rechner/", neu=True,
         text="Was kostet dein Fernseher, Kühlschrank oder Heizlüfter pro Jahr?"),
    dict(thema="strom", name="Heißluftfritteuse oder Backofen?", icon="🍟", url=None,
         text="Was ist für dein Essen wirklich günstiger?"),
    dict(thema="strom", name="Standby-Rechner", icon="🔌", url=None,
         text="Was dich Geräte kosten, die eigentlich aus sind."),
    dict(thema="strom", name="Lohnt sich ein Balkonkraftwerk?", icon="☀️", url=None,
         text="Ertrag, Ersparnis und wann es sich bezahlt macht."),
    dict(thema="einkaufen", name="Deal-Check", icon="🏷️", url=None,
         text="Echter Rabatt oder Fake-Preis? Zookie sagt es dir."),
    dict(thema="einkaufen", name="Grundpreis-Rechner", icon="⚖️", url=None,
         text="Lohnt die Großpackung wirklich?"),
]




def de_num(x, dec=0):
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def jahreskosten(p):
    kwh = p["w"] * (p["min"] / 60) / 1000 * p["days"] * 365 / 7
    return kwh, kwh * PREIS_CT / 100


def nutzung_text(p):
    m = p["min"]
    if m >= 1440:
        t = "rund um die Uhr"
    elif m >= 60:
        t = f"{de_num(m / 60, 1 if m % 60 else 0)} Std."
    else:
        t = f"{m} Min."
    if m < 1440:
        t += " am Tag" if p["days"] == 7 else f", {p['days']} Tage/Woche"
    return t


WERKZEUGE.append(dict(thema="geschenke", name="Geschenke-Finder", icon="", url=None,
                      text="Für wen, welches Budget? Zookie schlägt passende Ideen vor."))
RATGEBER = [
    dict(thema="strom", name="Die größten Stromfresser im Haushalt", url=None,
         text="Und wie du sie mit einem Messgerät findest."),
    dict(thema="strom", name="Wie viel Strom ist normal?", url=None,
         text="Verbrauch nach Haushaltsgröße im Vergleich."),
]


# ---------------------------------------------------------------- Bausteine
def zig(kind, n=44, depth=10):
    pts = []
    def bottom():
        out = []
        for k in range(n, -1, -1):
            x = f"{k / n * 100:.3f}%"
            y = "100%" if k % 2 == 0 else f"calc(100% - {depth}px)"
            out.append(f"{x} {y}")
        return out
    def top():
        out = []
        for k in range(0, n + 1):
            x = f"{k / n * 100:.3f}%"
            y = "0" if k % 2 == 0 else f"{depth}px"
            out.append(f"{x} {y}")
        return out
    if kind == "bottom":
        pts = ["0 0", "100% 0"] + bottom()
    elif kind == "top":
        pts = top() + ["100% 100%", "0 100%"]
    else:
        pts = top() + bottom()
    return ", ".join(pts)


def stripes(n=72, cls="stripes"):
    return f'<div class="{cls}" aria-hidden="true">' + "<span></span>" * n + "</div>"


def suchformular(input_id, placeholder="Was suchst du?", button="Bei Amazon suchen", note=True):
    hinweis = ('<p class="disclose"><strong>Anzeige:</strong> Die Suche öffnet Amazon mit unserem Partnerlink. '
               'Kaufst du dort etwas, bekommen wir eine kleine Provision. Dein Preis bleibt gleich.</p>') if note else ""
    return f"""<form class="search" action="https://www.amazon.de/s" method="get" target="_blank" role="search">
  <input type="hidden" name="tag" value="{TAG}">
  <label for="{input_id}" class="visually-hidden">Suchbegriff für die Amazon-Suche</label>
  <input type="search" id="{input_id}" name="k" placeholder="{placeholder}" required>
  <button class="btn" type="submit">{button}</button>
</form>{hinweis}"""


def bon_zeilen(items, r, done_label="jetzt rechnen"):
    out = []
    for w in items:
        if w.get("url"):
            out.append(f'<div class="line"><span class="name"><a href="{r}{w["url"]}">{html.escape(w["name"])}</a></span>'
                       f'<span class="val"><a href="{r}{w["url"]}">{done_label}</a></span>'
                       f'<span class="desc">{html.escape(w["text"])}</span></div>')
        else:
            out.append(f'<div class="line later"><span class="name">{html.escape(w["name"])}</span>'
                       f'<span class="val">bald</span><span class="desc">{html.escape(w["text"])}</span></div>')
    return "\n".join(out)


def zookie_skala(r):
    stufen = [("zookie-lacht-traenen", "Peanuts!", "unter 10 € im Jahr"),
              ("zookie-neutral", "Geht klar.", "10 bis 40 €"),
              ("zookie-skeptisch", "Läppert sich.", "40 bis 120 €"),
              ("zookie-arme-verschraenkt", "Nicht amused.", "120 bis 300 €"),
              ("zookie-geschockt", "Autsch!", "über 300 €")]
    items = "".join(
        f'<li data-in="{i * 70}"><div class="pic"><img src="{r}assets/img/{img}.webp" alt="Zookie: {say}" width="500" height="560" loading="lazy"></div>'
        f'<p class="say">{say}</p><p class="range">{rng}</p></li>' for i, (img, say, rng) in enumerate(stufen))
    return f"""
<section class="scale frame" aria-labelledby="skala-titel">
  <h2 id="skala-titel" data-in>Zookies Skala</h2>
  <p class="intro" data-in="80">So reagiert Zookie auf die Jahreskosten eines Geräts. Der Rechner zeigt dir sein Gesicht gleich mit an.</p>
  <ol>{items}</ol>
</section>
"""


# ---------------------------------------------------------------- Layout
def page(path, title, description, body, *, depth, nav="", extra_head="", scripts=(),
         noindex=False, og_image="assets/img/og-standard.png"):
    r = "../" * depth
    home = r or "./"
    canonical = f"{SITE}/{path}"
    robots = "noindex, nofollow" if (PREVIEW or noindex) else "index, follow"
    preview_bar = '<div class="preview">Vorschau – noch nicht veröffentlicht</div>' if PREVIEW else ""
    def cur(key):
        return ' aria-current="page"' if nav == key else ""
    bar_search = "" if nav == "start" else (
        '<div class="bar-search">' + suchformular("kopf-suche", "Bei Amazon suchen …", "Suchen", note=False)
        + '<p class="disclose"><strong>Anzeige:</strong> öffnet Amazon mit Partnerlink</p></div>')
    script_tags = "\n".join(f'<script src="{r}{s}" defer></script>' for s in ("assets/site.js",) + tuple(scripts))
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#111111">
<meta property="og:type" content="website">
<meta property="og:locale" content="de_DE">
<meta property="og:site_name" content="Lets-Try">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{BASE_URL}/{og_image}">
<link rel="icon" href="{r}assets/favicon.png">
<link rel="apple-touch-icon" href="{r}assets/apple-touch-icon.png">
<link rel="preload" href="{r}assets/fonts/big-shoulders-display-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{r}assets/style.css">
{extra_head}
</head>
<body>
{preview_bar}
<header class="bar frame">
  <a class="logo" href="{home}" aria-label="Lets-Try Startseite"><img src="{r}assets/logo.png" alt="Lets-Try" width="971" height="149"></a>
  {bar_search}
  <nav aria-label="Hauptmenü">
    <a href="{r}strom/"{cur('strom')}>Strom sparen</a>
    <a href="{home}#kassenzettel">Alle Werkzeuge</a>
    <a href="{home}#zookie">Über Zookie</a>
  </nav>
</header>
<main>
{body}
</main>
<footer class="frame">
  {stripes(140, "foot-band")}
  <div class="back paper zig-top">
    <div class="cols">
      <div>
        <p class="bye">Bis zum nächsten Bon.</p>
        <p class="msg">Lets-Try sammelt kleine Rechner und ehrliche Ratgeber, damit du vor dem Kauf weißt, was dich etwas wirklich kostet. Kostenlos, ohne Anmeldung, ohne Cookies.</p>
      </div>
      <div class="addr">
        <img class="stamp" src="{r}assets/img/zookie-kopf.webp" alt="Zookie als Briefmarke" width="160" height="160" loading="lazy">
        <a href="{r}strom/">Strom sparen</a>
        <a href="{r}strom/stromkosten-rechner/">Stromkosten-Rechner</a>
        <a href="https://www.pinterest.de/letstrydeals/" rel="noopener">Pinterest</a>
        <a href="https://www.instagram.com/letstrydeals" rel="noopener">Instagram</a>
        <a href="{r}impressum/">Impressum</a>
        <a href="{r}datenschutz/">Datenschutz</a>
      </div>
    </div>
    <p class="imprint">© 2026 lets-try.it · Links mit dem Hinweis „Anzeige“ sind Partnerlinks. Als Amazon-Partner verdiene ich an qualifizierten Verkäufen.</p>
  </div>
</footer>
{script_tags}
</body>
</html>
"""


def write(rel, content):
    f = OUT / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")


def jsonld(obj):
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False) + "</script>")


def preset(pid):
    return next(p for p in STROM_PRESETS if p["id"] == pid)


# ---------------------------------------------------------------- Startseite
def startseite():
    alle = []
    for t in THEMEN:
        items = [w for w in WERKZEUGE if w["thema"] == t["id"]]
        alle.append(f'<div class="group" data-in><h3>{t["name"]}</h3>{bon_zeilen(items, "")}</div>')
    beispiele = [("heizluefter", "Heizlüfter", "zookie-geschockt"),
                 ("kuehlschrank", "Kühlschrank", "zookie-skeptisch"),
                 ("led", "LED-Lampe", "zookie-lacht-traenen")]
    tabs, panels, imgs = [], [], []
    for i, (pid, label, pose) in enumerate(beispiele):
        p = preset(pid)
        kwh, eur = jahreskosten(p)
        sel = "true" if i == 0 else "false"
        tabs.append(f'<button type="button" role="tab" id="tab-{pid}" aria-controls="panel-{pid}" aria-selected="{sel}" '
                    f'tabindex="{0 if i == 0 else -1}" data-key="{pid}">{label}</button>')
        doener = eur / 8
        d_txt = "nicht mal ein Döner" if doener < 1 else f"rund {de_num(doener)} Döner"
        panels.append(f'<div role="tabpanel" id="panel-{pid}" aria-labelledby="tab-{pid}" data-panel="{pid}"{"" if i == 0 else " hidden"}>'
                      f'<p class="figure">{de_num(eur, 2)} €</p>'
                      f'<p class="desc">{de_num(p["w"])} Watt, {nutzung_text(p)}. Das sind {de_num(kwh)} kWh oder {d_txt} im Jahr.</p></div>')
        imgs.append(f'<img src="assets/img/{pose}.webp" alt="Zookies Reaktion auf den {label}" data-key="{pid}"'
                    f'{" class=\"on\"" if i == 0 else ""} width="500" height="560" loading="lazy">')
    body = f"""
<section class="hero frame" aria-labelledby="titel">
  <div class="hero-card paper zig-bottom">
    {stripes()}
    <div class="inner">
      <h1 id="titel" data-in>Erst rechnen, dann kaufen.</h1>
      <p class="lead" data-in="80">Kostenlose Rechner rund ums Sparen, und die Amazon-Suche gleich dazu. Mit Zookie, ohne Anmeldung, ohne Cookies.</p>
      <div data-in="160">{suchformular("start-suche")}</div>
    </div>
    <div class="quick" data-in="240">
      <a href="strom/stromkosten-rechner/">Stromkosten berechnen</a>
      <a href="strom/">Strom sparen</a>
      <a href="#kassenzettel">Alle Werkzeuge</a>
    </div>
  </div>
  <div class="stage" data-crossfade>
    <img class="on" src="assets/img/zookie-neutral.webp" alt="Zookie, ein blaues Monster mit gelben Augen" width="464" height="560">
    <img src="assets/img/zookie-skeptisch.webp" alt="" width="465" height="560">
    <img src="assets/img/zookie-lacht-traenen.webp" alt="" width="677" height="560">
    <img src="assets/img/zookie-arme-verschraenkt.webp" alt="" width="419" height="560">
  </div>
</section>

<section class="receipt-wrap frame" id="kassenzettel" aria-labelledby="kz-titel">
  <div class="receipt-side">
    <h2 id="kz-titel" data-in>Alles, was es hier gibt</h2>
    <p data-in="80">Jeder Rechner, jeder Ratgeber, sortiert nach Thema. Was schon fertig ist, kannst du sofort benutzen. Der Rest ist in Arbeit.</p>
    <img src="assets/img/zookie-arme-verschraenkt.webp" alt="Zookie mit verschränkten Armen" width="419" height="560" loading="lazy" data-in="160">
  </div>
  <div class="receipt paper zig-both">
    <div class="head" data-in>
      <p class="shop">Zookies Kassenzettel</p>
      <p>lets-try.it · Bon Nr. 0001 · {STAND}</p>
    </div>
    {"".join(alle)}
    <div class="total perf" data-in>
      <span class="label">Summe</span><span class="sum">0,00 €</span>
    </div>
    <p class="foot">Alles kostenlos. Geöffnet rund um die Uhr.<br>Bezahlt mit: Neugier.</p>
  </div>
</section>

<section class="example frame" data-examples aria-labelledby="bsp-titel">
  <div class="plate"><div class="sq">{"".join(imgs)}</div></div>
  <div class="text">
    <div>
      <h2 id="bsp-titel" data-in>Was kostet eigentlich …</h2>
      <div class="tabs" role="tablist" aria-label="Beispielgeräte">{"".join(tabs)}</div>
    </div>
    <div aria-live="polite">{"".join(panels)}</div>
    <div class="actions">
      <a class="primary" data-own data-base="strom/stromkosten-rechner/" href="strom/stromkosten-rechner/?geraet=heizluefter">Mit eigenen Werten rechnen</a>
      <a class="second" href="strom/">Alle Strom-Rechner</a>
    </div>
  </div>
</section>

<section class="letter-wrap frame" id="zookie" aria-labelledby="brief-titel">
  <div class="letter paper">
    <div class="top">
      <img class="portrait" src="assets/img/zookie-kopf.webp" alt="Zookie" width="160" height="160" loading="lazy">
      <h2 id="brief-titel" data-in>Post von Zookie</h2>
    </div>
    <p data-in>Hi, ich bin Zookie. Ich bin ein ziemlicher Chaoskopf, aber beim Geld werde ich plötzlich sehr genau.</p>
    <p data-in="60">Mich nervt, dass überall „Spare 50 %!“ steht, aber keiner sagt, was ein Gerät dich danach jeden Monat kostet. Ein billiger Heizlüfter kann im Jahr mehr Strom fressen, als er gekostet hat.</p>
    <p data-in="120">Deshalb baue ich hier kleine Rechner. Du gibst ein paar Zahlen ein, und ich sage dir ehrlich: <mark>lohnt sich</mark> oder lohnt sich nicht.</p>
    <p data-in="180">Wenn du danach etwas kaufen willst, kannst du direkt hier bei Amazon suchen. Dann bekommen wir eine kleine Provision, und du zahlst keinen Cent mehr. Damit finanziere ich meine Döner. Und die Rechner.</p>
    <p class="sign">Dein Zookie</p>
    <p class="role">Chaoskopf mit Sparfimmel</p>
    <div class="stub perf">
      <span>Idee für einen Rechner?</span>
      <a href="mailto:info@lets-try.it?subject=Idee%20f%C3%BCr%20einen%20Rechner">info@lets-try.it</a>
    </div>
  </div>
  <div class="side">
    <img src="assets/img/zookie-lacht-traenen.webp" alt="Zookie lacht Tränen" width="677" height="560" loading="lazy" data-in>
    <p data-in="80">Keine Sparseite, sondern eine Spaßseite. Mit Rechnern, die wirklich rechnen.</p>
  </div>
</section>
"""
    ld = jsonld({"@context": "https://schema.org", "@type": "WebSite",
                 "name": "Lets-Try", "url": SITE + "/", "inLanguage": "de-DE"})
    write("index.html", page("", "Lets-Try – erst nachrechnen, dann kaufen. Mit Zookie",
                             "Kostenlose Rechner und Ratgeber, bevor du kaufst: Strom sparen, clever einkaufen und mehr. Mit Amazon-Suche. Ohne Anmeldung, ohne Cookies.",
                             body, depth=0, nav="start", extra_head=ld))


# ---------------------------------------------------------------- Strom-Übersicht
def strom_uebersicht():
    werkzeuge = [w for w in WERKZEUGE if w["thema"] == "strom"]
    body = f"""
<section class="page-card frame" aria-labelledby="titel">
  <div class="paper zig-bottom">
    {stripes()}
    <div class="inner">
      <div>
        <h1 id="titel" data-in>Strom sparen im Haushalt</h1>
        <p class="lead" data-in="80">Welches Gerät frisst wie viel, was kostet das im Jahr, und wo lohnt sich Sparen wirklich? Hier rechnest du es aus, statt zu raten.</p>
        <a class="back-link" href="stromkosten-rechner/" data-in="160">Gleich losrechnen</a>
      </div>
      <img class="mascot" src="../assets/img/zookie-skeptisch.webp" alt="Zookie schaut skeptisch" width="465" height="560">
    </div>
  </div>
</section>

<section class="receipt-wrap frame" aria-labelledby="liste-titel">
  <div class="receipt-side">
    <h2 id="liste-titel" data-in>Zookies Faustregel</h2>
    <p data-in="80">Alles, was heizt oder kühlt, kostet viel. Alles, was nur leuchtet oder rechnet, meist wenig. Fang beim Sparen also bei Heizlüfter, Trockner und Backofen an, nicht bei der LED-Lampe.</p>
    <img src="../assets/img/zookie-stopp.webp" alt="Zookie hebt die Hände: Stopp" width="655" height="560" loading="lazy" data-in="160">
  </div>
  <div class="receipt paper zig-both">
    <div class="head" data-in>
      <p class="shop">Strom sparen</p>
      <p>Rechner und Ratgeber · Stand {STAND}</p>
    </div>
    <div class="group" data-in><h3>Rechner</h3>{bon_zeilen(werkzeuge, "../")}</div>
    <div class="group" data-in><h3>Ratgeber</h3>{bon_zeilen(RATGEBER, "../")}</div>
    <div class="total perf"><span class="label">Summe</span><span class="sum">0,00 €</span></div>
    <p class="foot">Alles kostenlos, ohne Anmeldung.</p>
  </div>
</section>
""" + zookie_skala("../")
    write("strom/index.html", page("strom/", "Strom sparen im Haushalt: Rechner und Ratgeber | Lets-Try",
                                   "Strom sparen mit kostenlosen Rechnern: Stromkosten pro Gerät berechnen, Stromfresser finden und herausfinden, wo sich Sparen wirklich lohnt.",
                                   body, depth=1, nav="strom"))


# ---------------------------------------------------------------- Stromkosten-Rechner
def stromkosten():
    rows = []
    for p in STROM_PRESETS[1:]:
        kwh, eur = jahreskosten(p)
        rows.append(f"<tr><td>{html.escape(p['name'])}</td><td class=\"num\"><strong>{de_num(eur, 2)} €</strong></td>"
                    f"<td class=\"num\">{de_num(p['w'])} W</td><td>{nutzung_text(p)}</td></tr>")
    faq = [
        ("Ist der Grundpreis meines Stromtarifs enthalten?",
         "Nein. Der Rechner nutzt nur den Arbeitspreis pro Kilowattstunde. Den Grundpreis zahlst du unabhängig davon, wie viel ein einzelnes Gerät verbraucht."),
        ("Warum stimmt das Typenschild nicht mit dem Verbrauch überein?",
         "Auf dem Typenschild steht die Höchstleistung. Geräte mit Thermostat wie Backofen, Heißluftfritteuse oder Kühlschrank heizen oder kühlen nicht durchgehend, sondern schalten zwischendurch ab. Im Schnitt brauchen sie deshalb weniger."),
        ("Wie rechne ich die kWh pro Jahr vom Energielabel in Watt um?",
         "Teile die kWh pro Jahr durch 8,76. Ein Kühlschrank mit 150 kWh im Jahr entspricht also rund 17 Watt im Dauerbetrieb."),
        ("Werden meine Eingaben gespeichert?",
         "Nein. Der Rechner läuft komplett in deinem Browser. Es werden keine Daten gespeichert oder an uns geschickt, und es gibt keine Cookies."),
    ]
    faq_html = "\n".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>" for q, a in faq)
    bsp = jahreskosten(preset("fritteuse"))
    body = f"""
<section class="page-card frame" aria-labelledby="titel">
  <div class="paper zig-bottom">
    {stripes()}
    <div class="inner">
      <div>
        <h1 id="titel" data-in>Stromkosten-Rechner</h1>
        <p class="lead" data-in="80">Was kostet dein Gerät pro Jahr? Gerät auswählen oder Watt eintragen, Nutzung angeben. Zookie druckt dir den Bon.</p>
        <a class="back-link" href="../" data-in="160">Zurück zu Strom sparen</a>
      </div>
      <img class="mascot" src="../../assets/img/zookie-neutral.webp" alt="Zookie" width="464" height="560">
    </div>
  </div>
</section>

<section class="calc frame" aria-label="Rechner">
  <form onsubmit="return false" aria-labelledby="eingabe-titel">
    <h2 id="eingabe-titel" data-in>Dein Gerät</h2>
    <div>
      <label for="geraet">Gerät</label>
      <select id="geraet"></select>
      <p class="hint">Die Vorschläge sind Richtwerte. Du kannst alles anpassen.</p>
    </div>
    <div>
      <label for="watt">Leistung</label>
      <div class="unit"><input type="number" id="watt" inputmode="decimal" min="0" step="1"><span>Watt</span></div>
    </div>
    <div>
      <span class="label" id="nutzung-label">Nutzung pro Tag</span>
      <div class="two" role="group" aria-labelledby="nutzung-label">
        <div class="unit"><label for="stunden" class="visually-hidden">Stunden</label><input type="number" id="stunden" inputmode="decimal" min="0" max="24" step="1"><span>Std.</span></div>
        <div class="unit"><label for="minuten" class="visually-hidden">Minuten</label><input type="number" id="minuten" inputmode="decimal" min="0" max="59" step="5"><span>Min.</span></div>
      </div>
    </div>
    <div class="two">
      <div><label for="tage">Tage pro Woche</label><input type="number" id="tage" inputmode="numeric" min="0" max="7" step="1"></div>
      <div><label for="preis">Strompreis</label><div class="unit"><input type="number" id="preis" inputmode="decimal" min="0" step="0.1" value="{PREIS_CT}" aria-describedby="preis-hint"><span>ct/kWh</span></div></div>
    </div>
    <p class="hint" id="preis-hint">{PREIS_CT} ct ist der durchschnittliche Haushaltsstrompreis 2026. Deinen genauen Arbeitspreis findest du auf deiner Stromrechnung.</p>
    <button type="button" class="btn add" id="hinzufuegen">Auf die Geräteliste setzen</button>
  </form>

  <div class="bon paper zig-both" aria-live="polite" data-in="120">
    <div class="head"><p class="shop">Zookies Bon</p><p>Stromkosten · Richtwerte ohne Gewähr</p></div>
    <div class="grand perf"><span class="label">Summe pro Jahr</span><span class="sum" id="kosten-jahr">–</span></div>
    <p class="doener" id="doener"></p>
    <div class="rows perf">
      <div class="row"><span>Gerät</span><span class="val" id="bon-geraet">–</span></div>
      <div class="row"><span>Leistung</span><span class="val" id="bon-watt">–</span></div>
      <div class="row"><span>Nutzung</span><span class="val" id="bon-nutzung">–</span></div>
      <div class="row"><span>Verbrauch pro Jahr</span><span class="val" id="bon-kwh">–</span></div>
      <div class="row"><span>Strompreis pro kWh</span><span class="val" id="bon-preis">–</span></div>
      <div class="row"><span>pro Monat</span><span class="val" id="kosten-monat">–</span></div>
      <div class="row"><span>pro Tag</span><span class="val" id="kosten-tag">–</span></div>
    </div>
    <div class="verdict">
      <img id="verdict-img" data-base="../../assets/img/" src="../../assets/img/zookie-neutral.webp" alt="Zookies Reaktion" width="88" height="100">
      <p><strong id="verdict-title">–</strong> <span id="verdict-text"></span></p>
    </div>
    <div class="list perf" id="liste" hidden>
      <h3>Deine Geräteliste</h3>
      <div id="liste-body"></div>
      <div class="grand"><span class="label">Zusammen pro Jahr</span><span class="sum" id="liste-summe">–</span></div>
    </div>
  </div>
</section>

<div class="frame"><p class="tip-band" id="geraete-tipp" hidden><strong>Zookies Spar-Tipp:</strong> <span id="geraete-tipp-text"></span></p></div>
""" + zookie_skala("../../") + f"""

<article class="prose frame" aria-labelledby="formel-titel">
  <h2 id="formel-titel" data-in>So rechnest du selbst</h2>
  <p>Die Formel ist einfacher, als sie aussieht:</p>
  <p class="formula" data-in="80">Watt × Stunden ÷ 1.000 = Kilowattstunden<br>Kilowattstunden × Strompreis = Kosten</p>
  <p>Ein Beispiel: Eine Heißluftfritteuse mit durchschnittlich 1.200 Watt läuft 30 Minuten, an 4 Tagen pro Woche. Das sind 1.200 × 0,5 ÷ 1.000 = 0,6 kWh pro Nutzung. Aufs Jahr gerechnet ergibt das rund {de_num(bsp[0])} kWh, bei {PREIS_CT} Cent pro kWh also etwa {de_num(bsp[1], 2)} € im Jahr.</p>

  <h2 data-in>Wie viel Watt hat mein Gerät?</h2>
  <ul>
    <li><strong>Typenschild:</strong> Dort steht die Höchstleistung. Geräte mit Thermostat brauchen im Schnitt weniger.</li>
    <li><strong>Energielabel:</strong> Bei Kühlschränken, Fernsehern oder Waschmaschinen steht dort der Verbrauch in kWh pro Jahr oder pro 100 Waschgänge.</li>
    <li><strong>Am genauesten: messen.</strong> Ein Strommessgerät kommt zwischen Steckdose und Gerät und zeigt dir, was das Gerät wirklich verbraucht, auch im Standby.</li>
  </ul>
  <div class="ad" data-in>
    <p><strong>Anzeige:</strong> Strommessgeräte gibt es schon für wenig Geld. Damit findest du die echten Stromfresser in deinem Haushalt.</p>
    <p><a href="{amazon_search('Strommessgerät Steckdose')}" rel="sponsored nofollow noopener" target="_blank">Strommessgeräte bei Amazon ansehen</a></p>
  </div>

  <h2 data-in>Welcher Strompreis stimmt?</h2>
  <p>Im Rechner sind {PREIS_CT} Cent pro kWh voreingestellt. Das ist laut BDEW der durchschnittliche Strompreis für Haushalte im Jahr 2026 (Stand: Herbst 2026). Wer einen günstigen Neukundentarif hat, zahlt oft weniger, in der Grundversorgung meist mehr. Am genauesten ist der <strong>Arbeitspreis</strong> auf deiner eigenen Stromrechnung.</p>

  <h2 data-in>Typische Verbrauchswerte</h2>
  <p>Richtwerte für die Leistung im Betrieb und eine typische Nutzung, gerechnet mit {PREIS_CT} ct/kWh. Dein Gerät kann deutlich abweichen.</p>
  <div style="overflow-x:auto">
  <table>
    <thead><tr><th>Gerät</th><th class="num">pro Jahr</th><th class="num">Leistung</th><th>Nutzung</th></tr></thead>
    <tbody>
{chr(10).join(rows)}
    </tbody>
  </table>
  </div>

  <h2 data-in>Häufige Fragen</h2>
  {faq_html}

  <p class="source">Stand: {STAND}. Strompreis-Quelle: <a href="https://www.bdew.de/service/daten-und-grafiken/bdew-strompreisanalyse/" rel="noopener" target="_blank">BDEW-Strompreisanalyse</a>. Alle Angaben ohne Gewähr.</p>
</article>
"""
    ld = jsonld([
        {"@context": "https://schema.org", "@type": "WebApplication",
         "name": "Stromkosten-Rechner", "applicationCategory": "UtilitiesApplication",
         "operatingSystem": "Alle", "inLanguage": "de-DE",
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
         "url": SITE + "/strom/stromkosten-rechner/"},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ])
    write("strom/stromkosten-rechner/index.html",
          page("strom/stromkosten-rechner/", "Stromkosten-Rechner: Was kostet mein Gerät pro Jahr? | Lets-Try",
               "Kostenloser Stromkosten-Rechner: Gerät wählen oder Watt eintragen und sofort sehen, was es pro Tag, Monat und Jahr kostet. Mit Richtwerten für typische Haushaltsgeräte.",
               body, depth=2, nav="strom", extra_head=ld,
               scripts=("assets/stromkosten-daten.js", "assets/stromkosten.js")))
    data = [{k: p[k] for k in ("id", "name", "w", "min", "days", "tip")} for p in STROM_PRESETS]
    write("assets/stromkosten-daten.js",
          "// Wird von build.py erzeugt – bitte dort ändern.\nwindow.STROM_PRESETS = "
          + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")


# ---------------------------------------------------------------- Rechtliches
def rechtliches():
    for name, title in (("impressum", "Impressum"), ("datenschutz", "Datenschutz")):
        raw = (ROOT / "sicherung" / name / "index.html").read_text(encoding="utf-8")
        main = re.search(r"<main[^>]*>(.*)</main>", raw, re.S).group(1)
        if name == "impressum":
            main = main.replace(
                '<li>Instagram: <a href="https://www.instagram.com/zookistake">instagram.com/zookistake</a></li>',
                '<li>Instagram: <a href="https://www.instagram.com/zookistake">instagram.com/zookistake</a></li>\n'
                '    <li>Facebook-Seite „Lets-Try Deals“</li>\n'
                '    <li>Pinterest „Lets-Try Deals“: <a href="https://www.pinterest.de/letstrydeals/">pinterest.de/letstrydeals</a></li>')
            main = main.replace("Beiträge mit Links in den genannten Kanälen sind Werbung (Anzeige).",
                                "Links mit dem Hinweis „Anzeige“ auf dieser Website sowie Beiträge mit Links in den genannten Kanälen sind Werbung.")
        else:
            main = main.replace(
                "In unseren Kanälen verlinken wir auf Angebote bei Amazon.",
                "Auf dieser Website und in unseren Kanälen verlinken wir auf Produkte und Suchergebnisse bei Amazon; das Suchfeld öffnet die Amazon-Suche mit unserer Partner-Kennung.")
            main = main.replace(
                "Schriften und Bilder werden direkt von unserem Server geladen.",
                "Schriften und Bilder werden direkt von unserem Server geladen.")
            main = main.replace(
                "Außerdem betreiben wir einen WhatsApp-Kanal",
                "Außerdem betreiben wir ein Pinterest-Profil (Pinterest Europe Ltd., Palmerston House, 2nd Floor, Fenian Street, Dublin 2, Irland), einen WhatsApp-Kanal")
        body = f'<div class="frame"><div class="legal paper zig-bottom">{main}</div></div>'
        write(f"{name}/index.html", page(f"{name}/", f"{title} – Lets-Try", title, body, depth=1, noindex=True))


def bilder():
    from PIL import Image, ImageDraw, ImageFont
    img_out = OUT / "assets" / "img"
    img_out.mkdir(parents=True, exist_ok=True)
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), (17, 17, 17))
    d = ImageDraw.Draw(im)
    d.rectangle((W - 470, 0, W, H), fill=(255, 204, 0))
    z = Image.open(SRC / "assets/img/zookie-neutral.webp").convert("RGBA")
    z = z.resize((int(z.width * 480 / z.height), 480))
    im.paste(z, (W - 235 - z.width // 2, H - z.height - 40), z)
    font = ImageFont.truetype(str(SRC / "assets/fonts/big-shoulders-display-latin-800-normal.woff2"), 120) \
        if False else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 70)
    d.text((64, 190), "ERST NACHRECHNEN.", font=font, fill=(255, 255, 255))
    d.text((64, 280), "DANN KAUFEN.", font=font, fill=(255, 204, 0))
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    d.text((64, 420), "Kostenlose Rechner von Zookie · lets-try.it", font=f2, fill=(210, 210, 210))
    logo = Image.open(SRC / "assets/logo.png").convert("RGBA")
    logo = logo.resize((340, int(logo.height * 340 / logo.width)))
    im.paste(logo, (64, 70), logo)
    im.save(img_out / "og-standard.png")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC / "assets", OUT / "assets")
    css = (OUT / "assets/style.css").read_text(encoding="utf-8")
    css = css.replace("ZIGBOTTOM", zig("bottom")).replace("ZIGBOTH", zig("both")).replace("ZIGTOP", zig("top"))
    (OUT / "assets/style.css").write_text(css, encoding="utf-8")
    startseite()
    strom_uebersicht()
    stromkosten()
    rechtliches()
    bilder()
    if PREVIEW:
        write(".htaccess", '<IfModule mod_headers.c>\n  Header set X-Robots-Tag "noindex, nofollow"\n</IfModule>\n')
    else:
        urls = ["", "strom/", "strom/stromkosten-rechner/"]
        today = date.today().isoformat()
        sm = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        sm += [f"  <url><loc>{SITE}/{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
        sm.append("</urlset>")
        write("sitemap.xml", "\n".join(sm) + "\n")
    print("fertig:", OUT)


if __name__ == "__main__":
    main()
