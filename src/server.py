#!/usr/bin/env python
"""Kjokkenskjerm: liten webserver for Nest Hub-siden.

/        kjokkensiden (castes til skjermen)
/lytt    platelytter: kjenner igjen laaten som spilles (aapnes paa selve telefonen)
/admin   oppsett fra mobilen: legg til oppskrifter via lenke, velg sted for vaer
Data lagres i data.json ved siden av denne filen.
"""
import base64
import html
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import requests

PORT = 8090
VERSION = "@@VERSION@@"
DIR = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(DIR, "data.json")
LOCK = threading.Lock()
UA = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/126.0 Mobile Safari/537.36",
    "Accept-Language": "nb-NO,nb;q=0.9,en;q=0.5",
}

INDEX_HTML = base64.b64decode("@@INDEX@@")
ADMIN_HTML = base64.b64decode("@@ADMIN@@")
LYTT_HTML = base64.b64decode("@@LYTT@@")

SEED = [
    {"name": "Vafler", "base": 10, "unit": "plater",
     "ing": ["4 egg", "1 dl sukker", "5 dl melk", "400 g hvetemel", "1 ts bakepulver",
             "1 ts kardemomme", "125 g smør, smeltet"],
     "steps": ["Visp egg og sukker lett sammen.",
               "Ha i melk, hvetemel, bakepulver og kardemomme. Visp til røren er glatt.",
               "Rør inn det smeltede smøret.",
               "La røren svelle i 20 minutter.",
               "Stek vaflene i et varmt vaffeljern til de er gylne."]},
    {"name": "Hveteboller", "base": 16, "unit": "boller",
     "ing": ["5 dl melk", "50 g gjær", "150 g smør", "1,5 dl sukker", "2 ts kardemomme",
             "0,5 ts salt", "900 g hvetemel", "1 egg til pensling"],
     "steps": ["Smelt smøret, ha i melken og varm til fingervarmt (37 °C).",
               "Smuldre gjæren i en bolle og rør den ut i melkeblandingen.",
               "Ha i sukker, kardemomme, salt og det meste av melet. Elt deigen smidig, ca. 10 minutter i maskin.",
               "Dekk til og hev til dobbel størrelse, ca. 45 minutter.",
               "Trill boller og legg dem på bakepapir. Dekk til og etterhev i 30 minutter.",
               "Sett ovnen på 225 °C. Pensle bollene med sammenvispet egg.",
               "Stek midt i ovnen i ca. 10 minutter, til de er gylne.",
               "Avkjøl på rist."]},
    {"name": "Pizzadeig", "base": 2, "unit": "pizzaer",
     "ing": ["3 dl lunkent vann", "25 g gjær", "2 ss olivenolje", "1 ts salt", "450 g hvetemel"],
     "steps": ["Rør gjæren ut i det lunkne vannet.",
               "Ha i olje, salt og mel. Elt deigen glatt og smidig, ca. 8 minutter.",
               "Dekk til og hev i 45 minutter.",
               "Sett ovnen på 250 °C med stekebrettet inne.",
               "Del deigen og kjevle eller trykk ut bunnene. Ha på saus og fyll.",
               "Stek på det varme brettet nederst i ovnen i ca. 10 minutter."]},
    {"name": "Grovbrød", "base": 2, "unit": "brød",
     "ing": ["7 dl lunkent vann", "50 g gjær", "1 ss salt", "2 ss olje", "2 ss sirup",
             "500 g sammalt hvete, grov", "200 g sammalt rug", "500 g hvetemel"],
     "steps": ["Rør gjæren ut i det lunkne vannet. Ha i salt, olje og sirup.",
               "Ha i melet og elt deigen godt, ca. 10 minutter i maskin.",
               "Dekk til og hev til dobbel størrelse, ca. 60 minutter.",
               "Form brødene og legg dem i smurte former. Dekk til og etterhev i 40 minutter.",
               "Sett ovnen på 200 °C.",
               "Stek på nederste rille i ca. 45 minutter.",
               "Ta brødene ut av formene og avkjøl på rist."]},
    {"name": "Pannekaker", "base": 12, "unit": "stk",
     "ing": ["3 egg", "6 dl melk", "3 dl hvetemel", "0,5 ts salt", "2 ss smør, smeltet"],
     "steps": ["Visp sammen mel, salt og halvparten av melken til en glatt røre.",
               "Visp inn resten av melken, eggene og det smeltede smøret.",
               "La røren svelle i 20 minutter.",
               "Stek tynne pannekaker i litt smør på middels varme."]},
    {"name": "Sjokoladekake", "base": 12, "unit": "biter",
     "ing": ["3 egg", "3 dl sukker", "150 g smør, smeltet", "2 dl melk", "270 g hvetemel",
             "4 ss kakao", "2 ts bakepulver", "2 ts vaniljesukker"],
     "steps": ["Sett ovnen på 175 °C og kle en liten langpanne med bakepapir.",
               "Visp egg og sukker til lys eggedosis.",
               "Bland mel, kakao, bakepulver og vaniljesukker, og sikt det i røren.",
               "Rør inn smeltet smør og melk til røren er glatt.",
               "Hell røren i formen og stek midt i ovnen i ca. 30 minutter.",
               "Avkjøl kaken før du har på glasur."]},
]


FAVS = ["Melk", "Brød", "Egg", "Smør", "Ost", "Kaffe", "Bananer", "Epler", "Poteter", "Løk", "Tomater",
        "Agurk", "Kylling", "Kjøttdeig", "Pasta", "Ris", "Yoghurt", "Juice", "Dopapir", "Tørkerull",
        "Oppvasktabletter"]


# ---------- lagring ----------
def load_data():
    try:
        with open(DATA, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        recipes = [dict(r, id=uuid.uuid4().hex[:8], source="") for r in SEED]
        d = {"recipes": recipes, "place": None}
    shop = d.setdefault("shop", {"items": [], "favs": list(FAVS)})
    shop.setdefault("counts", {})
    shop.setdefault("hidden", [])
    make_grid(shop)
    return d


def make_grid(shop):
    """Varene i rutenettet paa skjermen: favoritter pluss varer som er kjopt minst to ganger, mest brukte forst."""
    counts, hidden = shop["counts"], shop["hidden"]
    names, seen = [], set()
    for n in shop["favs"]:
        if n.lower() not in seen:
            seen.add(n.lower())
            names.append(n)
    for low, c in counts.items():
        if c["n"] >= 2 and low not in seen and low not in hidden:
            seen.add(low)
            names.append(c["name"])
    order = {n: i for i, n in enumerate(names)}
    names.sort(key=lambda n: (-counts.get(n.lower(), {"n": 0})["n"], order[n]))
    shop["grid"] = names[:36]


def count_item(shop, item):
    if item.get("counted"):
        return
    item["counted"] = True
    c = shop["counts"].setdefault(item["name"].lower(), {"n": 0, "name": item["name"]})
    c["n"] += 1


def shop_op(d, body):
    shop, op = d["shop"], body.get("op")
    name = clean(body.get("name") or "")[:40]
    low = name.lower()
    if op == "add" and name:
        hit = next((i for i in shop["items"] if i["name"].lower() == low), None)
        if hit:
            if hit["done"]:
                hit["counted"] = False
            hit["done"] = False
        elif len(shop["items"]) < 150:
            shop["items"].append({"id": uuid.uuid4().hex[:8], "name": name, "done": False})
        if body.get("fav") and low not in [f.lower() for f in shop["favs"]] and len(shop["favs"]) < 60:
            shop["favs"].append(name)
    elif op == "toggle":
        for i in shop["items"]:
            if i["id"] == body.get("id"):
                i["done"] = not i["done"]
                if i["done"]:
                    count_item(shop, i)
    elif op == "sent":
        for i in shop["items"]:
            if not i["done"]:
                count_item(shop, i)
    elif op == "remove":
        shop["items"] = [i for i in shop["items"] if i["id"] != body.get("id")]
    elif op == "clear":
        shop["items"] = [i for i in shop["items"] if not i["done"]]
    elif op == "clearall":
        shop["items"] = []
    elif op == "fav" and name:
        shop["hidden"] = [x for x in shop["hidden"] if x != low]
        if low not in [f.lower() for f in shop["favs"]] and len(shop["favs"]) < 60:
            shop["favs"].append(name)
    elif op == "unfav":
        shop["favs"] = [f for f in shop["favs"] if f.lower() != low]
        if low and low not in shop["hidden"]:
            shop["hidden"].append(low)
    make_grid(shop)


def save_data(d):
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DATA)


# ---------- oppskrift fra lenke ----------
class Problem(Exception):
    pass


def clean(s):
    s = re.sub(r"<[^>]+>", " ", str(s))
    s = html.unescape(html.unescape(s))
    return re.sub(r"\s+", " ", s).strip()


def walk(o):
    if isinstance(o, list):
        for x in o:
            yield from walk(x)
    elif isinstance(o, dict):
        yield o
        for v in o.values():
            if isinstance(v, (list, dict)):
                yield from walk(v)


def is_recipe(o):
    t = o.get("@type")
    return t == "Recipe" or (isinstance(t, list) and "Recipe" in t)


def steps_of(x):
    out = []
    if isinstance(x, str):
        for part in re.split(r"(?:\r?\n)+|</p>|</li>|<br\s*/?>", x):
            part = clean(part)
            if part:
                out.append(part)
    elif isinstance(x, list):
        for item in x:
            out.extend(steps_of(item))
    elif isinstance(x, dict):
        if "itemListElement" in x:
            out.extend(steps_of(x["itemListElement"]))
        else:
            t = clean(x.get("text") or x.get("name") or "")
            if t:
                out.append(t)
    return out


def yield_of(y):
    if isinstance(y, list):
        y = max((str(v) for v in y), key=len, default="")
    y = clean(y or "")
    m = re.search(r"(\d+)\s*(.*)", y)
    if not m or int(m.group(1)) < 1:
        return 1, "x"
    unit = m.group(2).strip(" .:") or "porsjoner"
    return int(m.group(1)), unit[:14]


def fetch_recipe(url):
    if not re.match(r"https?://", url, re.I):
        url = "https://" + url
    try:
        r = requests.get(url, headers=UA, timeout=20)
    except requests.RequestException:
        raise Problem("Fikk ikke åpnet siden. Sjekk lenken.")
    if r.status_code != 200:
        raise Problem("Siden svarte med feil %d." % r.status_code)
    if "charset" not in r.headers.get("content-type", "").lower():
        r.encoding = r.apparent_encoding or "utf-8"
    page = r.text
    blocks = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I)
    found = None
    for b in blocks:
        b = b.strip()
        for cand in (b, html.unescape(b)):
            try:
                data = json.loads(cand, strict=False)
            except ValueError:
                continue
            for o in walk(data):
                if is_recipe(o) and o.get("recipeIngredient"):
                    found = o
                    break
            if found:
                break
        if found:
            break
    if not found:
        raise Problem("Fant ingen oppskrift på den siden. Prøv en annen kilde, eller send den til Claude.")
    ing = [clean(i) for i in found.get("recipeIngredient", []) if clean(i)]
    steps = steps_of(found.get("recipeInstructions"))
    if not ing or not steps:
        raise Problem("Siden mangler ingredienser eller fremgangsmåte i lesbart format.")
    img = found.get("image")
    if isinstance(img, list):
        img = img[0] if img else ""
    if isinstance(img, dict):
        img = img.get("url") or ""
    img = img if isinstance(img, str) and re.match(r"https?://", img) else ""
    base, unit = yield_of(found.get("recipeYield"))
    return {
        "id": uuid.uuid4().hex[:8],
        "name": clean(found.get("name") or "Oppskrift")[:60],
        "base": base, "unit": unit, "ing": ing[:60], "steps": steps[:40],
        "source": urlparse(r.url).netloc.replace("www.", ""),
        "image": img[:500],
    }


def find_place(name):
    try:
        r = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                         params={"name": name, "count": 10, "language": "nb"}, timeout=15)
        hits = r.json().get("results") or []
    except (requests.RequestException, ValueError):
        raise Problem("Fikk ikke søkt etter stedet akkurat nå.")
    if not hits:
        raise Problem("Fant ikke «%s». Prøv et større sted i nærheten." % name)
    hit = next((h for h in hits if h.get("country_code") == "NO"), hits[0])
    label = hit["name"] + (", " + hit["admin1"] if hit.get("admin1") else "")
    return {"name": label, "lat": round(hit["latitude"], 3), "lon": round(hit["longitude"], 3)}


NOW_CACHE = {}


def now_playing(ch):
    """Tittel og artist for en NRK-kanal akkurat naa. Tomt svar hvis NRK ikke gir noe."""
    if not re.fullmatch(r"[a-z0-9_,]{1,60}", ch or ""):
        return {}
    hit = NOW_CACHE.get(ch)
    if hit and time.time() - hit[0] < 20:
        return hit[1]
    out = {}
    for cid in ch.split(","):
        try:
            r = requests.get("https://psapi.nrk.no/channels/%s/liveelements/now" % cid, headers=UA, timeout=6)
            cur = (r.json() or {}).get("current") or {}
            title = clean(cur.get("title") or "")
            if title:
                out = {"title": title[:80], "artist": clean(cur.get("description") or "")[:80]}
                break
        except Exception:
            continue
    NOW_CACHE[ch] = (time.time(), out)
    return out


# ---------- platelytter ----------
VINYL = {"now": None, "misses": 0, "last": 0}
VINYL_LOG = os.path.join(DIR, "plater.json")
SHAZAM = "https://amp.shazam.com/discovery/v5/en-US/NO/iphone/-/tag/%s/%s"


def vinyl_log():
    try:
        with open(VINYL_LOG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def vinyl_state(hit=False):
    if VINYL["now"] and time.time() - VINYL["last"] > 240:
        VINYL["now"] = None
    return {"now": VINYL["now"], "hit": hit, "log": vinyl_log()[-6:][::-1]}


def identify(sig, ms):
    """Slaar opp et lydfingeravtrykk hos Shazam (uoffisielt). None betyr ukjent laat."""
    if not re.fullmatch(r"[A-Za-z0-9+/=]{64,9000}", sig):
        raise Problem("Ugyldig lydprøve.")
    body = {"timezone": "Europe/Oslo", "timestamp": int(time.time() * 1000), "context": {}, "geolocation": {},
            "signature": {"uri": "data:audio/vnd.shazam.sig;base64," + sig, "samplems": ms}}
    try:
        r = requests.post(SHAZAM % (str(uuid.uuid4()).upper(), str(uuid.uuid4()).upper()), json=body, timeout=12,
                          params={"sync": "true", "webv3": "true", "sampling": "true", "connected": "",
                                  "shazamapiversion": "v3", "sharehub": "true", "hubv5minorversion": "v5.1",
                                  "hidelb": "true", "video": "v3"},
                          headers={"X-Shazam-Platform": "IPHONE", "X-Shazam-AppVersion": "14.1.0", "Accept": "*/*",
                                   "Accept-Language": "en-US", "User-Agent": UA["User-Agent"]})
    except requests.RequestException:
        raise Problem("Får ikke kontakt med Shazam. Er telefonen på nett?")
    if r.status_code != 200:
        raise Problem("Shazam svarte med feil %d. Prøver igjen om et minutt." % r.status_code)
    try:
        t = r.json().get("track") or {}
    except ValueError:
        raise Problem("Shazam ga et uventet svar. Prøver igjen om et minutt.")
    if not t.get("title"):
        return None
    meta = {m.get("title"): m.get("text") for x in t.get("sections") or [] for m in x.get("metadata") or []}
    cover = (t.get("images") or {}).get("coverart") or ""
    return {"title": clean(t["title"])[:100], "artist": clean(t.get("subtitle") or "")[:100],
            "album": clean(meta.get("Album") or "")[:100], "year": clean(meta.get("Released") or "")[:10],
            "cover": cover if cover.startswith("https://") else ""}


def vinyl_update(body):
    if body.get("silent"):
        VINYL.update(now=None, misses=0)
        return vinyl_state()
    hit = identify(str(body.get("sig", "")), int(body.get("ms") or 0))
    if not hit:
        VINYL["misses"] += 1
        if VINYL["misses"] >= 4:
            VINYL["now"] = None
        return vinyl_state()
    old = VINYL["now"] or {}
    VINYL.update(now=hit, misses=0, last=time.time())
    if (old.get("title"), old.get("artist")) != (hit["title"], hit["artist"]):
        with LOCK:
            log = vinyl_log()
            log.append({"t": int(time.time()), "title": hit["title"], "artist": hit["artist"], "album": hit["album"]})
            with open(VINYL_LOG + ".tmp", "w", encoding="utf-8") as f:
                json.dump(log[-3000:], f, ensure_ascii=False)
            os.replace(VINYL_LOG + ".tmp", VINYL_LOG)
    return vinyl_state(True)


# ---------- radio fra telefonen (Bluetooth-hoyttaler) ----------
MPV_SOCK = os.path.join(DIR, "mpv.sock")
BT = {"proc": None, "name": "", "url": "", "vol": 80, "wait": False, "gen": 0}
# MacroDroid paa telefonen kobler til hoyttalerne naar denne adressen kalles
BT_WAKE = "http://127.0.0.1:8080/hoyttaler"
BT_WAKE_WAIT = 6
BT_LOCK = threading.Lock()


def mpv_cmd(*cmd):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
            c.settimeout(2)
            c.connect(MPV_SOCK)
            c.sendall(json.dumps({"command": list(cmd)}).encode() + b"\n")
            c.recv(500)
        return True
    except OSError:
        return False


def bt_running():
    return BT["proc"] is not None and BT["proc"].poll() is None


def bt_wake():
    """Ber MacroDroid koble til hoyttalerne. False hvis det ikke er satt opp."""
    try:
        return requests.get(BT_WAKE, timeout=2).ok
    except requests.RequestException:
        return False


def bt_start(gen, delay):
    time.sleep(delay)
    with BT_LOCK:
        if gen != BT["gen"]:
            return  # stoppet eller byttet kanal mens vi ventet
        BT["proc"] = subprocess.Popen(
            ["mpv", "--no-video", "--no-ytdl", "--no-terminal", "--volume=%d" % BT["vol"],
             "--input-ipc-server=" + MPV_SOCK,
             "--stream-lavf-o=reconnect=1,reconnect_streamed=1,reconnect_delay_max=10", "--", BT["url"]],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        BT["wait"] = False


def bt_state():
    on = BT["wait"] or bt_running()
    return {"playing": on, "waiting": BT["wait"], "name": BT["name"] if on else "", "url": BT["url"] if on else ""}


def bt_stop():
    BT["gen"] += 1
    BT["wait"] = False
    p, BT["proc"] = BT["proc"], None
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def bt_op(body):
    op = body.get("op")
    with BT_LOCK:
        if "vol" in body:
            BT["vol"] = max(0, min(100, int(body["vol"])))
        if op == "play":
            url = str(body.get("url", ""))
            if not re.match(r"https?://", url):
                raise Problem("Ugyldig radioadresse.")
            if not shutil.which("mpv"):
                raise Problem("Avspilleren mangler på telefonen. Kjør i Termux: pkg install mpv")
            waiting, running = BT["wait"], bt_running()
            bt_stop()
            BT.update(name=clean(str(body.get("name", "")))[:60], url=url)
            woke = not running and (waiting or bt_wake())
            BT["wait"] = True
            threading.Thread(target=bt_start, args=(BT["gen"], BT_WAKE_WAIT if woke else 0), daemon=True).start()
            return dict(bt_state(), waiting=woke)
        elif op == "connect":
            bt_wake()
        elif op == "stop":
            bt_stop()
        elif op == "vol":
            mpv_cmd("set_property", "volume", BT["vol"])
        return bt_state()


# ---------- webserver ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json; charset=utf-8", code=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self.send(INDEX_HTML, "text/html; charset=utf-8")
        elif path.rstrip("/") == "/admin":
            self.send(ADMIN_HTML, "text/html; charset=utf-8")
        elif path.rstrip("/") == "/lytt":
            self.send(LYTT_HTML, "text/html; charset=utf-8")
        elif path == "/api/vinyl":
            self.send(vinyl_state())
        elif path == "/api/version":
            self.send({"version": VERSION})
        elif path == "/api/bt":
            self.send(bt_state())
        elif path == "/api/now":
            q = urlparse(self.path).query
            m = re.search(r"(?:^|&)ch=([^&]*)", q)
            self.send(now_playing(m.group(1) if m else ""))
        elif path == "/api/data":
            with LOCK:
                self.send(load_data())
        else:
            self.send({"error": "Finnes ikke."}, code=404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 10000)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            body = {}
        try:
            if path == "/api/recipe":
                rec = fetch_recipe(str(body.get("url", "")).strip())
                with LOCK:
                    d = load_data()
                    d["recipes"].append(rec)
                    save_data(d)
                self.send(dict(d, added=rec["name"]))
            elif path == "/api/recipe/delete":
                with LOCK:
                    d = load_data()
                    d["recipes"] = [r for r in d["recipes"] if r.get("id") != body.get("id")]
                    save_data(d)
                self.send(d)
            elif path == "/api/shop":
                with LOCK:
                    d = load_data()
                    shop_op(d, body)
                    save_data(d)
                self.send(d)
            elif path == "/api/bt":
                self.send(bt_op(body))
            elif path == "/api/vinyl":
                self.send(vinyl_update(body))
            elif path == "/api/place":
                place = find_place(str(body.get("name", "")).strip())
                with LOCK:
                    d = load_data()
                    d["place"] = place
                    save_data(d)
                self.send(d)
            else:
                self.send({"error": "Finnes ikke."}, code=404)
        except Problem as e:
            self.send({"error": str(e)})
        except Exception:
            self.send({"error": "Noe gikk galt på telefonen. Prøv igjen."})


if __name__ == "__main__":
    mpv_cmd("quit")  # stopper radio som henger igjen etter forrige oppstart
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
