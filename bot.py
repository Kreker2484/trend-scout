"""Roblox trend scout. Plain Python, no AI, no API keys. Reads public Roblox stats, keeps history in data.json, writes index.html."""
import glob, json, os, re, time, math, html, uuid, statistics, urllib.request, urllib.parse
from datetime import datetime, timezone

MAX_GAMES = 4000      # how many games to keep tracking
MIN_PLAYERS = 100     # ignore games smaller than this
WORDS = """simulator tycoon obby horror ragdoll merge clicker incremental evolution +1 for animals egg pets steal grow build cook cafe restaurant shop store
mall hotel school hospital police firefighter superhero zombie survival anomaly escape hide and seek tag draw guess word quiz puzzle chess cards
racing car crash train plane truck sled ski downhill fishing mining farm cleaning wash decorate dress up salon anime ninja pirate dragon dinosaur
monster shark cat dog tower defense battlegrounds shooter sniper sword boxing soccer basketball prison bank heist space planet island city roleplay
baby family teacher boss job factory idle rng 2 player co-op troll""".split()
S = uuid.uuid4().hex
NOW = int(time.time())

STOP = NOW + 11 * 60   # stop asking Roblox after 11 minutes and use what we have
COUNT = {"ok": 0, "slow down": 0, "failed": 0}

def get(url, tries=4):
    err = "out of time"
    for i in range(tries):
        if time.time() > STOP: break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "trend-scout (hobby project)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(.3)
                COUNT["ok"] += 1
                return json.load(r)
        except Exception as e:
            err = e
            slow = getattr(e, "code", 0) == 429
            if slow: COUNT["slow down"] += 1
            time.sleep(min(20, 5 * (i + 1)) if slow else 2)
    COUNT["failed"] += 1
    if COUNT["failed"] <= 15: print("failed:", url[:110], err, flush=True)
    return None

def walk(o):
    """Every game object anywhere in a Roblox answer."""
    if isinstance(o, dict):
        if o.get("universeId") and "playerCount" in o: yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)

def discover():
    found = {}
    def add(o, src):
        for g in walk(o):
            f = found.setdefault(str(g["universeId"]), {"n": 0})
            f["n"] = max(f["n"], g.get("playerCount") or 0)
            for k, a in (("name", "name"), ("place", "rootPlaceId"), ("up", "totalUpVotes"), ("down", "totalDownVotes")):
                if g.get(a): f[k] = g[a]
    base = "https://apis.roblox.com/explore-api/v1/"
    for dev in ("computer", "high_end_phone"):
        token = ""
        for _ in range(8):
            d = get(f"{base}get-sorts?sessionId={S}&device={dev}&country=all" + (f"&sortsPageToken={urllib.parse.quote(token)}" if token else ""))
            if not d: break
            for s in d.get("sorts") or []: add(s, s.get("sortId", ""))
            token = d.get("nextSortsPageToken")
            if not token: break
    for sort in ("up-and-coming", "top-trending", "top-playing-now", "fun-with-friends", "top-revisited"):
        add(get(f"{base}get-sort-content?sessionId={S}&sortId={sort}&device=all&country=all"), sort)
    words = [w for w in WORDS if len(w) > 2 or w == "+1"]
    k = NOW // 10800 * 37 % len(words); words = [d["q"] for d in asked()] + words[k:] + words[:k]   # start somewhere else each scan
    for w in words:
        if time.time() > NOW + 6 * 60: break
        add(get(f"https://apis.roblox.com/search-api/omni-search?searchQuery={urllib.parse.quote(w)}&pageType=all&sessionId={S}", 2), "search")
    print("found", len(found), "games", COUNT, round(time.time() - NOW), "seconds", flush=True)
    return found

def asked():
    """What was searched for on the page: those words and games are kept in every scan."""
    L = [json.load(open(f, encoding="utf8")) for f in glob.glob("s/*.json")]
    return sorted(L, key=lambda d: -d["at"])[:12]

def chunks(l, n):
    for i in range(0, len(l), n): yield l[i:i + n]

TH = [(n, re.compile(r, re.I)) for n, r in [
 ("Horror & anomaly", r"horror|anomal|haunt|scary|creepy|nightmare|purge|siren|backrooms|liminal|not (my|auntie)|bleak"),
 ("Ragdoll", r"ragdoll"), ("Crash & destruction", r"crash|damage|destruct|destroy|flood|engine|wreck|smash"),
 ("Job & life sims", r"teacher|boss|patrol|cop\b|police|studio|clean|wash|hospital|\bbe a |become|restaurant|cafe|café|bakery|salon|mall|shop|store|tycoon|empire"),
 ("Build it yourself", r"build|voxel|craft|decorate|sandbox|grow a "), ("For animals / eggs / pets", r"for (the )?(animals|eggs?|mobs|anime|dinos)|\begg|pets?\b|tame|hatch"),
 ("+1 evolution", r"\+1|evolution|evolve"), ("Drawing & word & puzzle", r"draw|\bword|quiz|guess|chess|merge|puzzle|color"),
 ("Obby & tower", r"obby|parkour|tower of|climb|jump"), ("Tower defense", r"defen[sc]e|\btd\b"), ("Fighting & shooters", r"fps|shooter|sniper|combat|pvp|fight|duel|battle|boxing|arena"),
 ("Hide & party", r"hide|musical|\btag\b|minigame"), ("Cars & racing", r"\bcars?\b|racing|race|drive|driving|drift|bike"), ("Downhill & sleds", r"hill|sled|slide|slope|skat|\bski"),
 ("Anime", r"anime|shinobi|ninja|jujutsu|naruto|piece|titan"), ("Steal games", r"\bsteal|brainrot|thief|heist"), ("Survival", r"surviv|nights|days")]]
SEAS = re.compile(r"santa|krampus|christmas|xmas|gift|snow|new year|halloween|easter|valentine", re.I)
clean = lambda n: re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]|\([^)]*(upd|new|beta)[^)]*\)", "", n, flags=re.I)).strip() or n
cl = lambda x: max(0, min(1, x))

def near(points, hours, tol):
    """The saved point closest to so many hours ago, or None."""
    c = [p for p in points if abs((NOW - p[0]) / 3600 - hours) <= tol]
    return min(c, key=lambda p: abs((NOW - p[0]) / 3600 - hours)) if c else None

def thin(points):
    """Keep every scan of the last 27 hours, then one a day for 8 days."""
    keep, days = [], set()
    for p in sorted(points, reverse=True):
        age = (NOW - p[0]) / 3600
        if age <= 27: keep.append(p)
        elif age <= 200:
            d = p[0] // 86400   # calendar day, so a kept point stays kept as it ages
            if d not in days: days.add(d); keep.append(p)
    return sorted(keep)

def scan(db):
    G = db.setdefault("games", {})
    found = discover()
    if len(found) < 50: raise SystemExit("Roblox gave almost no games, so nothing was changed. The next run will try again.")
    # Visits and launch dates need a separate, slower lookup. Most useful games first: never looked up, then not on any list, then oldest lookup.
    want = [u for u, f in found.items() if f["n"] >= MIN_PLAYERS] + [u for u in G if u not in found]
    want += [u for d in asked() for u in d["ids"] if u not in found and u not in G]
    rank = lambda u: (0 if not G.get(u, {}).get("made") else 1 if u not in found else 2, G.get(u, {}).get("looked", 0) // 10800, -found.get(u, {}).get("n", 0))
    det, bad = {}, 0
    for c in chunks(sorted(set(want), key=rank), 50):
        if bad >= 4 or time.time() > STOP: break
        d = get("https://games.roblox.com/v1/games?universeIds=" + ",".join(c))
        bad = 0 if d else bad + 1
        for g in (d or {}).get("data") or []: det[str(g["id"])] = g
    print("looked up", len(det), "of", len(set(want)), COUNT, round(time.time() - NOW), "seconds", flush=True)
    for u in set(want):
        g, f = det.get(u, {}), found.get(u, {})
        if not g and not f: continue
        n = g["playing"] if g.get("playing") is not None else f.get("n", 0)
        if u not in G and n < MIN_PLAYERS: continue
        x = G.setdefault(u, {"p": [], "seen": NOW, "name": "?", "place": None, "made": ""})
        if f.get("name"): x.update(name=f["name"], place=f.get("place") or x["place"])
        if f.get("up"): x["v"] = [f["up"], f.get("down", 0)]
        if g: x.update(name=g.get("name") or x["name"], place=g.get("rootPlaceId") or x["place"], made=(g.get("created") or "")[:10], vis=g.get("visits") or 0, looked=NOW)
        x["p"] = thin(x["p"] + [[NOW, n]])
    for u in [u for u, x in G.items() if not x["p"] or NOW - x["p"][-1][0] > 5 * 86400 or max(p[1] for p in x["p"]) < MIN_PLAYERS]: del G[u]
    for u in sorted(G, key=lambda u: -max(p[1] for p in G[u]["p"]))[MAX_GAMES:]: del G[u]
    db["scans"] = db.get("scans", 0) + 1; db["at"] = NOW
    return found

def rate(db, norm=None):
    rows = []
    def base(hours, tol):   # how the whole of Roblox moved, so evenings and weekends don't look like trends
        r = [x["p"][-1][1] / q[1] for x in db["games"].values() for q in [near(x["p"][:-1], hours, tol)] if q and q[1] >= 300 and x["p"][-1][0] == NOW]
        return statistics.median(r) if len(r) >= 30 else 1
    b1, b7 = norm or (base(24, 2.5) or 1, base(168, 13) or 1)
    today = datetime.now(timezone.utc).date()
    for u, x in db["games"].items():
        t, n = x["p"][-1][:2]
        if t != NOW: continue
        v = x.get("vis") if NOW - x.get("looked", 0) < 30 * 3600 else None
        d, w = near(x["p"][:-1], 24, 2.5), near(x["p"][:-1], 168, 13)
        day = round(100 * (n / d[1] / b1 - 1)) if d and d[1] >= 50 else None
        week = round(100 * (n / w[1] / b7 - 1)) if w and w[1] >= 50 else None
        try: age = max(1, (today - datetime.fromisoformat(x["made"]).date()).days)
        except ValueError: age = None
        a = x.get("v") or [0, 0]; like = 100 * a[0] / sum(a) if sum(a) >= 50 else None
        per = n / (v / 1000) if v else None
        parts = []
        if per: parts.append((35, cl(math.log2(per / .5) / 4)))
        gr = max([g for g in (day and day * 3, week) if g is not None], default=None)
        if gr is not None: parts.append((30, cl(math.log10(max(1, 1 + gr / 100)) / 1.3)))
        if like: parts.append((15, cl((like - 70) / 25)))
        if age: parts.append((20, cl(1 - (age - 14) / 76)))
        W = sum(p for p, _ in parts) or 1
        s = 100 * sum(p * q for p, q in parts) / W * (.35 + .65 * W / 100) * cl(.4 + math.log10(max(n, 10)) / 6.6)
        name = clean(x["name"]); seas = bool(SEAS.search(name))
        if seas: s *= .6
        if like and like < 70: s *= .75
        st = "Seasonal" if seas else "Cooling" if day is not None and day < -25 else "Already big" if n > 60000 or (age or 999) > 60 else "Taking off" if n > 15000 else "Early"
        rows.append(dict(u=u, place=x["place"], game=name, players=n, per=per and round(per, 1), day=day, week=week, like=like and round(like), age=age, stage=st, score=round(s),
                         new=x["seen"] == NOW and db["scans"] > 1, themes=[t for t, r in TH if r.search(x["name"])]))
    return sorted(rows, key=lambda r: -r["score"])

def genres(rows, key, cut):
    out = []
    for t, _ in TH:
        g = [r for r in rows if t in r["themes"] and r[key] is not None and r["players"] >= 200 or (t in r["themes"] and r[key] is not None and r[key] < -50)]
        up, dn = sorted([r for r in g if r[key] >= cut], key=lambda r: -r["players"]), [r for r in g if r[key] <= -cut]
        if up or dn: out.append((t, len(up), len(dn), ", ".join(r["game"] for r in up[:3])))
    return sorted(out, key=lambda x: -(x[1] - x[2]) / (x[1] + x[2] + 3))

def page(db, rows):
    from zoneinfo import ZoneInfo
    e = lambda x: html.escape(str(x)); t = datetime.fromtimestamp(NOW, ZoneInfo("Europe/Ljubljana"))
    link = lambda r: f'<a href="https://www.roblox.com/games/{r["place"]}">{e(r["game"])}</a>'
    top = [r for r in rows if r["stage"] in ("Early", "Taking off") and (r["like"] or 0) >= 80][:5]
    wk = sorted([r for r in rows if r["week"] and r["week"] > 0 and r["players"] >= 2000 and r["stage"] != "Seasonal"], key=lambda r: -r["week"])[:5]
    dy = sorted([r for r in rows if r["day"] and r["day"] > 0 and r["players"] >= 500 and r["stage"] != "Seasonal"], key=lambda r: -r["day"])[:10]
    sg = lambda v: "" if v is None else f"{v:+,}%"
    info = lambda r: ", ".join(filter(None, [r["stage"], f'{r["players"]:,} players', r["like"] and f'{r["like"]}% likes', r["age"] and f'{r["age"]} days old']))
    card = lambda i, r: f'<div class="card"><h3>{i}. {link(r)}</h3><p>' + "".join(f'<span class="st"><b>{v}</b>{l}</span>' for v, l in ((f'{r["players"]:,}', "players"), (r["per"], "per 1K visits"), (r["like"], "% likes"), (r["age"], "days old"), (sg(r["day"]), "in 24 h")) if v) + "</p></div>"
    line = lambda r, k: f'<div class="row"><p>{link(r)} <span class="r">{sg(r[k])}</span></p><p class="sm">{e(info(r))}</p></div>'
    def gen(key, cut):
        L = genres(rows, key, cut); m = max([a + b for _, a, b, _ in L] or [1])
        return "".join(f'<div class="row"><p><b>{e(n)}</b> <span class="r">{a} up, {b} down</span></p><div class="track"><div class="up" style="width:{99*a/m:.0f}%"></div><div class="dn" style="width:{99*b/m:.0f}%"></div></div><p class="sm">{"Up: " + e(x) if x else ""}</p></div>' for n, a, b, x in L)
    ask = "Here are today's top rising Roblox games from my trend scout. For each one, check how many copies exist and give me one original idea I can build alone: " + "; ".join(f'{r["game"]} ({r["players"]:,} players, {r["per"]} per 1K visits, {r["like"]}% likes, {r["age"]} days old)' for r in top)
    none = lambda h: f"<p>This fills in after about {h} of scans.</p>"
    repo = os.environ.get("GITHUB_REPOSITORY", "Kreker2484/trend-scout")
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Roblox trend scout</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#fff;color:#14213a;font:17px/1.5 -apple-system,"Segoe UI",Roboto,Arial,sans-serif;-webkit-text-size-adjust:100%}}a{{color:inherit}}p{{margin:8px 0}}
.head{{background:#0b63d6;color:#fff;padding:32px 0 26px}}.in{{max-width:760px;margin:0 auto;padding:0 18px}}h1{{font-size:38px;line-height:1.05;margin:0 0 10px;font-weight:800}}h2{{font-size:26px;line-height:1.15;margin:40px 0 4px;font-weight:800}}h3{{font-size:21px;line-height:1.25;margin:0;font-weight:800}}
.sm{{font-size:14px;color:#5a6780}}.head .sm{{color:#dbe9ff}}.card,.ask{{background:#eaf3ff;border-radius:14px;padding:16px 18px;margin:12px 0}}.st{{display:inline-block;margin:0 16px 6px 0;font-size:14px;color:#5a6780}}.st b{{display:block;font-size:23px;line-height:1.2;color:#14213a}}
.row{{padding:10px 0;border-top:1px solid #d5deec}}.row p{{margin:3px 0}}.r{{float:right;font-weight:700;margin-left:10px}}.track{{height:12px;margin:6px 0;clear:both;overflow:hidden}}.up,.dn{{float:left;height:12px;background:#179a5b}}.dn{{background:#d9433b}}
table{{width:100%;border-collapse:collapse;font-size:15px;margin-top:10px}}th,td{{padding:9px 4px;border-bottom:1px solid #d5deec;text-align:right;vertical-align:top}}th:first-child,td:first-child{{text-align:left}}
form{{display:flex;margin:12px 0 6px}}input{{flex:1;min-width:0;font:inherit;color:#14213a;background:#fff;border:2px solid #0b63d6;border-radius:10px 0 0 10px;padding:11px 12px;margin:0;-webkit-appearance:none}}.btn{{display:inline-block;font:inherit;font-weight:700;color:#fff;background:#0b63d6;border:0;border-radius:10px;padding:12px 18px;text-decoration:none;cursor:pointer}}form .btn{{border-radius:0 10px 10px 0}}.chip{{display:inline-block;background:#eaf3ff;border-radius:16px;padding:5px 13px;margin:0 8px 8px 0;font-size:15px}}.gap{{margin:30px 0 8px}}p.grow{{color:#0f7a45;font-weight:600}}
@media(prefers-color-scheme:dark){{body{{background:#0f1726;color:#eef3fb}}.card,.ask,.chip{{background:#1b2942}}p.grow{{color:#5fd39a}}.sm,.st{{color:#a9b7cf}}.st b{{color:#eef3fb}}.row,th,td{{border-color:#2c3b57}}}}
</style></head><body><div class="head"><div class="in"><h1>Roblox trend scout</h1><p class="sm">Scan {db["scans"]}, {t.day} {t:%b}, {t:%H:%M} Slovenian time. Tracking {len(rows):,} games.</p></div></div><div class="in">
<h2>What do you want to make?</h2><p class="sm">Type a kind of game, a game you like, or a short description.</p><form id="sf" data-repo="{e(repo)}"><input id="q" type="text" maxlength="120" placeholder="horror game" aria-label="Kind of game" autocomplete="off"><button class="btn">Search</button></form><div id="old"></div><div id="out"></div>
<h2>Top 5 today</h2><p class="sm">Best scores that aren't already huge or seasonal. Above 3 players per 1,000 visits is strong.</p>{"".join(card(i, r) for i, r in enumerate(top, 1)) or "<p>Nothing strong right now.</p>"}
<h2>Get ideas</h2><p class="sm">Hold to copy this and send it to Claude when you want ideas.</p><div class="ask">{e(ask)}</div>
<h2>Top 5 this week</h2><p class="sm">Biggest growth in 7 days, compared with Roblox as a whole.</p>{"".join(line(r, "week") for r in wk) or none("a week")}
<h2>Fastest in 24 hours</h2>{"".join(line(r, "day") for r in dy) or none("a day")}
<h2>Genres today</h2><p class="sm">Games that grew or shrank at least 20% in 24 hours.</p>{gen("day", 20) or none("a day")}
<h2>Genres this week</h2><p class="sm">Games that grew or shrank at least 40% in 7 days.</p>{gen("week", 40) or none("a week")}
<h2>Top 50</h2><table><tr><th>Game</th><th>Score</th><th>Players</th><th>24 h</th></tr>{"".join(f"<tr><td>{link(r)}<br><span class=sm>{e(r['stage'])}</span></td><td>{r['score']}</td><td>{r['players']:,}</td><td>{sg(r['day'])}</td></tr>" for r in rows[:50])}</table><p style="margin-bottom:40px"></p></div><script src="app.js?v={NOW}"></script></body></html>'''

def alert(db, rows):
    """Optional: sends new early spikes to a Discord channel if DISCORD_WEBHOOK is set."""
    hook = os.environ.get("DISCORD_WEBHOOK"); told = db.setdefault("told", {})
    for u in [u for u, t in told.items() if NOW - t > 14 * 86400]: del told[u]
    hot = [r for r in rows if r["u"] not in told and r["stage"] in ("Early", "Taking off") and (r["per"] or 0) >= 5 and (r["like"] or 0) >= 85 and (r["age"] or 99) <= 45 and r["players"] >= 500][:5]
    if not hook or not hot: return
    text = "**New early spikes**\n" + "\n".join(f'[{r["game"]}](<https://www.roblox.com/games/{r["place"]}>): {r["players"]:,} players, {r["per"]} per 1K visits, {r["like"]}% likes, {r["age"]} days old' for r in hot)
    try:
        urllib.request.urlopen(urllib.request.Request(hook, json.dumps({"content": text[:1900], "allowed_mentions": {"parse": []}}).encode(), {"Content-Type": "application/json", "User-Agent": "trend-scout"}), timeout=20)
        for r in hot: told[r["u"]] = NOW
    except Exception as e: print("Discord message failed:", getattr(e, "code", type(e).__name__))

if __name__ == "__main__":
    db = json.load(open("data.json", encoding="utf8")) if os.path.exists("data.json") else {}
    scan(db); rows = rate(db); alert(db, rows)
    open("index.html", "w", encoding="utf8").write(page(db, rows))
    import search
    slim = [{k: r[k] for k in ("u", "place", "game", "players", "per", "day", "week", "like", "age")} for r in rows if r["players"] >= 50]
    json.dump({"syn": search.SYN, "fill": sorted(search.FILL), "games": slim}, open("games.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(db, open("data.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    print("done:", len(rows), "games, scan", db["scans"])
