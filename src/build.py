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


def karten(items, r, more=None):
    out = []
    for w in items:
        if w.get("url"):
            badge = '<span class="badge new">Neu</span>' if w.get("neu") else ""
            out.append(f'<a class="tool" href="{r}{w["url"]}">{badge}<span class="icon" aria-hidden="true">{w["icon"]}</span>'
                       f'<h3>{html.escape(w["name"])}</h3><p>{html.escape(w["text"])}</p><span class="go">{more or "Öffnen"} →</span></a>')
        else:
            out.append(f'<div class="tool soon"><span class="badge">Bald</span><span class="icon" aria-hidden="true">{w["icon"]}</span>'
                       f'<h3>{html.escape(w["name"])}</h3><p>{html.escape(w["text"])}</p></div>')
    return '<div class="tools">' + "\n".join(out) + "</div>"


def suchformular(css_class, input_id, placeholder="Amazon-Suche", button="Suchen"):
    return f"""<form class="{css_class}" action="https://www.amazon.de/s" method="get" target="_blank" rel="sponsored noopener" role="search">
  <input type="hidden" name="tag" value="{TAG}">
  <label for="{input_id}" class="visually-hidden">Suchbegriff für die Amazon-Suche</label>
  <input type="search" id="{input_id}" name="k" placeholder="{placeholder}" required>
  <button class="btn btn-primary" type="submit">{button}</button>
</form>"""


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


# ---------------------------------------------------------------- Layout
def page(path, title, description, body, *, depth, nav="", extra_head="", scripts=(),
         noindex=False, og_image="assets/img/og-standard.png"):
    r = "../" * depth
    canonical = f"{SITE}/{path}"
    robots = "noindex, nofollow" if (PREVIEW or noindex) else "index, follow"
    preview_bar = ('<div class="preview-bar">Vorschau – noch nicht veröffentlicht</div>'
                   if PREVIEW else "")
    def cur(key):
        return ' aria-current="page"' if nav == key else ""
    head_search = "" if nav == "start" else (
        '<div class="head-search"><span class="ad-label">Anzeige</span>'
        + suchformular("search-form small", "kopf-suche") + "</div>")
    script_tags = "\n".join(f'<script src="{r}{s}" defer></script>' for s in scripts)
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
<link rel="stylesheet" href="{r}assets/style.css">
{extra_head}
</head>
<body>
{preview_bar}
<header class="site-head wrap">
  <a class="logo" href="{r or './'}" aria-label="Lets-Try Startseite"><img src="{r}assets/logo.png" alt="Lets-Try" width="971" height="149"></a>
  {head_search}
  <nav aria-label="Hauptmenü">
    <a href="{r}strom/"{cur('strom')}>Strom sparen</a>
    <a href="{r or './'}#themen"{cur('start')}>Alle Themen</a>
  </nav>
</header>
<main>
{body}
</main>
<footer class="site-foot wrap">
  <div>Links mit dem Hinweis „Anzeige“ sind Partnerlinks. Als Amazon-Partner verdiene ich an qualifizierten Verkäufen. Für dich ändert sich am Preis nichts.</div>
  <nav aria-label="Fußzeile">
    <a href="{r or './'}">Start</a>
    <a href="{r}strom/">Strom sparen</a>
    <a href="{r}strom/stromkosten-rechner/">Stromkosten-Rechner</a>
    <a href="{r}impressum/">Impressum</a>
    <a href="{r}datenschutz/">Datenschutz</a>
  </nav>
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


# ---------------------------------------------------------------- Seiten
def startseite():
    neueste = [w for w in WERKZEUGE if w.get("url")]
    themen = []
    for t in THEMEN:
        n = sum(1 for w in WERKZEUGE if w["thema"] == t["id"] and w.get("url"))
        info = f"{n} Werkzeug{'e' if n != 1 else ''}" if n else "Kommt bald"
        if t["url"]:
            themen.append(f'<a class="tool theme" href="{t["url"]}"><span class="icon" aria-hidden="true">{t["icon"]}</span>'
                          f'<h3>{t["name"]}</h3><p>{t["text"]}</p><span class="go">{info} →</span></a>')
        else:
            themen.append(f'<div class="tool theme soon"><span class="badge">Bald</span><span class="icon" aria-hidden="true">{t["icon"]}</span>'
                          f'<h3>{t["name"]}</h3><p>{t["text"]}</p></div>')
    body = f"""
<section class="hero wrap">
  <div>
    <h1>Erst nachrechnen.<br><span>Dann kaufen.</span></h1>
    <p class="lead">Such direkt bei Amazon oder lass Zookie vorher nachrechnen, ob sich das lohnt.</p>
    <div class="hero-search">
      {suchformular("search-form big", "start-suche", "Was suchst du?", "Bei Amazon suchen")}
      <p class="note"><span class="ad-label">Anzeige</span>Die Suche öffnet Amazon mit unserem Partnerlink. Kaufst du dort etwas, bekommen wir eine kleine Provision. Dein Preis bleibt gleich.</p>
    </div>
  </div>
  <figure>
    <img src="assets/img/zookie-neutral.webp" alt="Zookie, ein blaues Monster mit gelben Augen" width="464" height="560">
    <figcaption>Zookie. Chaoskopf mit Sparfimmel.</figcaption>
  </figure>
</section>

<section class="section wrap" id="themen">
  <h2>Themen</h2>
  <p class="sub">Rechner und Ratgeber, sortiert nach Thema. Kostenlos, ohne Anmeldung, ohne Cookies.</p>
  <div class="tools">
    {"".join(themen)}
  </div>
</section>

<section class="section wrap">
  <h2>Neueste Werkzeuge</h2>
  <p class="sub">Alles rechnet direkt in deinem Browser.</p>
  {karten(neueste, "", "Jetzt rechnen")}
</section>

<section class="section wrap">
  <div class="zookie-box">
    <img src="assets/img/zookie-arme-verschraenkt.webp" alt="Zookie mit verschränkten Armen" width="419" height="560" loading="lazy">
    <div>
      <h2>Wer ist Zookie?</h2>
      <p>Zookie ist unser blaues Maskottchen: ein Chaoskopf mit Sparfimmel. Er rechnet nach, bevor er kauft, und sagt dir ehrlich, wenn sich etwas nicht lohnt.</p>
      <p><strong>Keine Sparseite, sondern eine Spaßseite.</strong> Mit Rechnern, die wirklich rechnen.</p>
    </div>
  </div>
</section>
"""
    ld = jsonld({"@context": "https://schema.org", "@type": "WebSite",
                 "name": "Lets-Try", "url": SITE + "/", "inLanguage": "de-DE"})
    write("index.html", page("", "Lets-Try – erst nachrechnen, dann kaufen. Mit Zookie",
                             "Kostenlose Rechner und Ratgeber, bevor du kaufst: Strom sparen, clever einkaufen und mehr. Mit Amazon-Suche. Ohne Anmeldung, ohne Cookies.",
                             body, depth=0, nav="start", extra_head=ld))


def strom_uebersicht():
    werkzeuge = [w for w in WERKZEUGE if w["thema"] == "strom"]
    body = f"""
<section class="page-head wrap">
  <div class="crumbs"><a href="../">Start</a> › Strom sparen</div>
  <h1>Strom sparen im Haushalt</h1>
  <p>Welches Gerät frisst wie viel, was kostet das im Jahr, und wo lohnt sich Sparen wirklich? Hier rechnest du es aus, statt zu raten.</p>
</section>

<section class="section wrap">
  <h2>Rechner</h2>
  <p class="sub">Kostenlos und ohne Anmeldung. Alles rechnet direkt in deinem Browser.</p>
  {karten(werkzeuge, "../", "Jetzt rechnen")}
</section>

<section class="section wrap">
  <h2>Ratgeber</h2>
  <p class="sub">Kommen bald.</p>
  <div class="tools">
    <div class="tool soon"><span class="badge">Bald</span><span class="icon" aria-hidden="true">🔎</span><h3>Die größten Stromfresser im Haushalt</h3><p>Und wie du sie mit einem Messgerät findest.</p></div>
    <div class="tool soon"><span class="badge">Bald</span><span class="icon" aria-hidden="true">💡</span><h3>Wie viel Strom ist normal?</h3><p>Verbrauch nach Haushaltsgröße im Vergleich.</p></div>
  </div>
</section>

<section class="section wrap">
  <div class="zookie-box">
    <img src="../assets/img/zookie-skeptisch.webp" alt="Zookie schaut skeptisch" width="465" height="560" loading="lazy">
    <div>
      <h2>Zookies Faustregel</h2>
      <p>Alles, was heizt oder kühlt, kostet viel. Alles, was nur leuchtet oder rechnet, meist wenig. Fang beim Sparen also bei Heizlüfter, Trockner und Backofen an, nicht bei der LED-Lampe.</p>
    </div>
  </div>
</section>
"""
    write("strom/index.html", page("strom/", "Strom sparen im Haushalt: Rechner und Ratgeber | Lets-Try",
                                   "Strom sparen mit kostenlosen Rechnern: Stromkosten pro Gerät berechnen, Stromfresser finden und herausfinden, wo sich Sparen wirklich lohnt.",
                                   body, depth=1, nav="strom"))


def stromkosten():
    rows = []
    for p in STROM_PRESETS[1:]:
        kwh, eur = jahreskosten(p)
        rows.append(f"<tr><td>{html.escape(p['name'])}</td><td class=\"num\"><strong>{de_num(eur, 2)} €</strong></td>"
                    f"<td class=\"num\">{de_num(p['w'])} W</td><td>{nutzung_text(p)}</td></tr>")
    table = "\n".join(rows)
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
    faq_html = "\n".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>"
                         for q, a in faq)
    body = f"""
<section class="page-head wrap">
  <div class="crumbs"><a href="../../">Start</a> › <a href="../">Strom sparen</a> › Stromkosten-Rechner</div>
  <h1>Stromkosten-Rechner: Was kostet dein Gerät pro Jahr?</h1>
  <p>Gerät auswählen oder Watt eintragen, Nutzungsdauer angeben, fertig. Du siehst sofort die Kosten pro Tag, Monat und Jahr.</p>
</section>

<section class="wrap">
  <div class="calc">
    <form class="panel stack" onsubmit="return false" aria-label="Eingaben">
      <h2>Dein Gerät</h2>
      <div>
        <label for="geraet">Gerät</label>
        <select id="geraet"></select>
        <div class="field-hint">Die Vorschläge sind Richtwerte. Du kannst alles anpassen.</div>
      </div>
      <div>
        <label for="watt">Leistung</label>
        <div class="inline-unit"><input type="number" id="watt" inputmode="decimal" min="0" step="1"><span>Watt</span></div>
      </div>
      <div>
        <span style="display:block;font-weight:700;font-size:16px;margin-bottom:6px">Nutzung pro Tag</span>
        <div class="grid-2">
          <div><label for="stunden" class="sr" style="position:absolute;left:-9999px">Stunden</label>
            <div class="inline-unit"><input type="number" id="stunden" inputmode="decimal" min="0" max="24" step="1"><span>Std.</span></div></div>
          <div><label for="minuten" class="sr" style="position:absolute;left:-9999px">Minuten</label>
            <div class="inline-unit"><input type="number" id="minuten" inputmode="decimal" min="0" max="59" step="5"><span>Min.</span></div></div>
        </div>
      </div>
      <div class="grid-2">
        <div>
          <label for="tage">Tage pro Woche</label>
          <input type="number" id="tage" inputmode="numeric" min="0" max="7" step="1">
        </div>
        <div>
          <label for="preis">Strompreis</label>
          <div class="inline-unit"><input type="number" id="preis" inputmode="decimal" min="0" step="0.1" value="{PREIS_CT}"><span>ct/kWh</span></div>
        </div>
      </div>
      <div class="field-hint">{PREIS_CT} ct ist der durchschnittliche Haushaltsstrompreis 2026. Deinen genauen Arbeitspreis findest du auf deiner Stromrechnung.</div>
    </form>

    <div class="panel result" aria-live="polite">
      <div class="big-label">Kosten pro Jahr</div>
      <div class="big" id="kosten-jahr">–</div>
      <div class="big-label">Das sind <span id="doener">–</span> im Jahr.</div>
      <dl>
        <dt>pro Monat</dt><dd id="kosten-monat">–</dd>
        <dt>pro Tag</dt><dd id="kosten-tag">–</dd>
        <dt>Verbrauch pro Jahr</dt><dd id="kwh-jahr">–</dd>
      </dl>
      <div class="verdict">
        <img id="verdict-img" data-base="../../assets/img/" src="../../assets/img/zookie-neutral.webp" alt="Zookies Reaktion" width="96" height="116">
        <p><strong id="verdict-title">–</strong> <span id="verdict-text"></span></p>
      </div>
      <div style="margin-top:18px"><button type="button" class="btn btn-ghost btn-small" id="hinzufuegen">+ Zur Geräteliste hinzufügen</button></div>
      <div class="list-box" id="liste" hidden>
        <table>
          <thead><tr><th>Gerät</th><th class="num">pro Jahr</th><th></th></tr></thead>
          <tbody id="liste-body"></tbody>
          <tfoot><tr><td>Zusammen</td><td class="num" id="liste-summe">–</td><td></td></tr></tfoot>
        </table>
      </div>
    </div>
  </div>

  <div class="tip" id="geraete-tipp" hidden><p><strong>Zookies Spar-Tipp:</strong> <span id="geraete-tipp-text"></span></p></div>
</section>

<article class="wrap narrow prose">
  <h2>So rechnest du Stromkosten selbst aus</h2>
  <p>Die Formel ist einfacher, als sie aussieht:</p>
  <p><strong>Watt × Stunden ÷ 1.000 = Kilowattstunden (kWh)</strong><br>
     <strong>kWh × Strompreis = Kosten</strong></p>
  <p>Ein Beispiel: Eine Heißluftfritteuse mit durchschnittlich 1.200 Watt läuft 30 Minuten, an 4 Tagen pro Woche. Das sind 1.200 × 0,5 ÷ 1.000 = 0,6 kWh pro Nutzung. Aufs Jahr gerechnet ergibt das rund 125 kWh, bei {PREIS_CT} Cent pro kWh also etwa {de_num(jahreskosten(STROM_PRESETS[2])[1], 2)} € im Jahr.</p>

  <h2>Woher weiß ich, wie viel Watt mein Gerät hat?</h2>
  <ul>
    <li><strong>Typenschild:</strong> Dort steht die Höchstleistung. Geräte mit Thermostat brauchen im Schnitt weniger.</li>
    <li><strong>Energielabel:</strong> Bei Kühlschränken, Fernsehern oder Waschmaschinen steht dort der Verbrauch in kWh pro Jahr oder pro 100 Waschgänge.</li>
    <li><strong>Am genauesten: messen.</strong> Ein Strommessgerät kommt zwischen Steckdose und Gerät und zeigt dir, was das Gerät wirklich verbraucht, auch im Standby.</li>
  </ul>
  <div class="tip">
    <p><span class="ad-label">Anzeige</span><strong>Strommessgeräte</strong> gibt es schon für wenig Geld. Damit findest du die echten Stromfresser in deinem Haushalt.
    <a href="{amazon_search('Strommessgerät Steckdose')}" rel="sponsored nofollow noopener" target="_blank">Strommessgeräte bei Amazon ansehen →</a></p>
  </div>

  <h2>Welcher Strompreis ist der richtige?</h2>
  <p>Im Rechner ist ein Strompreis von {PREIS_CT} Cent pro kWh voreingestellt. Das ist laut BDEW der durchschnittliche Strompreis für Haushalte im Jahr 2026 (Stand: Herbst 2026). Wer einen günstigen Neukundentarif hat, zahlt oft weniger, in der Grundversorgung meist mehr. Am genauesten ist der <strong>Arbeitspreis</strong> von deiner eigenen Stromrechnung.</p>

  <h2>Typische Verbrauchswerte im Überblick</h2>
  <p>Richtwerte für die Leistung im Betrieb und eine typische Nutzung, gerechnet mit {PREIS_CT} ct/kWh. Dein Gerät kann deutlich abweichen.</p>
  <div style="overflow-x:auto">
  <table>
    <thead><tr><th>Gerät</th><th class="num">pro Jahr</th><th class="num">Leistung</th><th>Nutzung</th></tr></thead>
    <tbody>
{table}
    </tbody>
  </table>
  </div>

  <h2>Häufige Fragen</h2>
  {faq_html}

  <p class="note">Stand: {STAND}. Strompreis-Quelle: <a href="https://www.bdew.de/service/daten-und-grafiken/bdew-strompreisanalyse/" rel="noopener" target="_blank">BDEW-Strompreisanalyse</a>. Alle Angaben ohne Gewähr.</p>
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


def rechtliches():
    for name, title in (("impressum", "Impressum"), ("datenschutz", "Datenschutz")):
        raw = (ROOT / "sicherung" / name / "index.html").read_text(encoding="utf-8")
        main = re.search(r"<main[^>]*>(.*)</main>", raw, re.S).group(1)
        main = re.sub(r'\s*<nav class="legal-nav">.*?</nav>', "", main, flags=re.S)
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
                "Auf dieser Website und in unseren Kanälen verlinken wir auf Produkte und Suchergebnisse bei Amazon; das Suchfeld auf der Startseite öffnet die Amazon-Suche mit unserer Partner-Kennung.")
            main = main.replace(
                "Außerdem betreiben wir einen WhatsApp-Kanal",
                "Außerdem betreiben wir ein Pinterest-Profil (Pinterest Europe Ltd., Palmerston House, 2nd Floor, Fenian Street, Dublin 2, Irland), einen WhatsApp-Kanal")
        body = f'<div class="legal wrap narrow">{main}</div>'
        write(f"{name}/index.html", page(f"{name}/", f"{title} – Lets-Try", title, body,
                                         depth=1, noindex=True))


def bilder():
    from PIL import Image, ImageDraw, ImageFont
    img_out = OUT / "assets" / "img"
    img_out.mkdir(parents=True, exist_ok=True)
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), (17, 17, 17))
    z = Image.open(SRC / "assets/img/zookie-neutral.webp").convert("RGBA")
    z = z.resize((int(z.width * 520 / z.height), 520))
    im.paste(z, (W - z.width - 70, H - z.height - 40), z)
    d = ImageDraw.Draw(im)
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f1 = ImageFont.truetype(bold, 74)
    f2 = ImageFont.truetype(bold, 34)
    d.text((70, 150), "Strom sparen.", font=f1, fill=(255, 255, 255))
    d.text((70, 240), "Mit Köpfchen.", font=f1, fill=(255, 204, 0))
    d.text((70, 380), "Kostenlose Rechner von Zookie", font=f2, fill=(200, 200, 200))
    logo = Image.open(SRC / "assets/logo.png").convert("RGBA")
    logo = logo.resize((360, int(logo.height * 360 / logo.width)))
    im.paste(logo, (70, 60), logo)
    im.save(img_out / "og-standard.png")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SRC / "assets", OUT / "assets")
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
