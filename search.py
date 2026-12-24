"""Scan Roblox for one kind of game. Started by a GitHub issue titled "Scan: horror game". Plain Python, no AI, no API keys.
python3 search.py        scans for what is in the ASK setting and writes s/<name>.json
python3 search.py site   puts the web page together in the folder site"""
import glob, json, math, os, re, shutil, statistics, sys, time, urllib.parse
import bot

# Words that usually mean the same kind of game. Add your own lines here.
SYN = {k: v.split(",") for k, v in (l.split(":") for l in """horror:scary,creepy,haunted,backrooms,anomaly,nightmare,monster
scary:horror,creepy,haunted,nightmare
tycoon:empire,factory,business
simulator:sim
obby:parkour,tower of,climb,jump
anime:ninja,jujutsu,shinobi,titan,slayer
racing:race,car,drift,speed
car:cars,racing,drift,driving
cooking:cook,restaurant,kitchen,bakery,cafe,food
cafe:coffee,restaurant,bakery,cooking
restaurant:cooking,cafe,kitchen,food
shop:store,mall,mart,supermarket
store:shop,mall,mart,supermarket
pet:pets,animals,egg,hatch,tame
animal:pet,zoo,egg,tame
survival:survive,nights,island,zombie
fighting:battlegrounds,combat,pvp,duel,boxing
shooter:fps,gun,sniper,shooting
roleplay:rp,city,life,school
football:soccer,goal,striker
soccer:football,goal,striker
fishing:fish,angler,sea,ocean
farm:farming,garden,grow,harvest
farming:farm,garden,grow,harvest
merge:merging,combine
incremental:clicker,idle,+1
clicker:incremental,idle,tap,+1
idle:incremental,clicker,afk
steal:thief,heist,brainrot,rob
ragdoll:physics,fling,fall
fashion:dress,outfit,makeover,salon
quiz:guess,trivia,word
prison:jail,escape,police
escape:prison,puzzle,anomaly
zombie:undead,apocalypse,infection,survival
rpg:quest,dungeon,sword,boss
viking:norse,raid,sword
dinosaur:dino,dinos,jurassic
flood:tsunami,disaster,boat
boat:ship,raft,sea,sailing
sled:ski,snow,avalanche,downhill
medieval:kingdom,castle,knight
space:planet,rocket,alien
war:army,military,tank,soldier
superhero:hero,powers,villain
train:railway,subway
plane:airplane,flight,pilot
building:build,sandbox,craft
mining:mine,dig,ore
firefighter:fire,rescue,firefighters
police:cop,prison,patrol
story:adventure,mystery
puzzle:logic,brain,quiz""".split("\n"))}
FILL = set("""a an the game games roblox like similar to i want make making made idea ideas for of with and or in on at where you your they them that this is are
it its my kind type some new good best scan find me please about style based can could would should have has get be do does by from as so into very really just also something
people players serve customers different things thing lots many find looking create popular trending cool fun""".split())

# What to mix in. Key = a theme the bot already tracks. {x} = what was typed.
MIX = {
 "+1 evolution": ("+1 {x} evolution", "Players gain +1 every second and visibly change form at each milestone, with {x} as the setting and as the thing they turn into.", "One map, 10 forms, a rebirth button and a leaderboard."),
 "Steal games": ("Steal it: {x} edition", "Players collect {x} items that earn money at their base, and can sneak into other bases to steal them.", "6 bases, 20 items in 5 rarities, a base lock timer."),
 "Job & life sims": ("Run a {x} business", "Players serve customers in a {x} setting, earn cash, then hire staff and open new rooms.", "One building, 3 customer orders, 5 upgrades, 1 helper to hire."),
 "Build it yourself": ("Build your own {x}", "Players build a {x} creation from parts, then test it and earn more the further or longer it lasts.", "20 parts, one test track, cash for each run."),
 "For animals / eggs / pets": ("{x} with pets", "Players hatch pets that do the {x} work with them, and rare pets reach places normal ones can't.", "3 eggs, 15 pets, 3 zones."),
 "Ragdoll": ("{x} ragdoll", "Every hit or fall in the {x} setting sends players flying, and the distance pays cash for bigger launches.", "One map, one launcher, 8 upgrades. Funny clips do the promotion."),
 "Crash & destruction": ("Destroy the {x} world", "Players smash a {x} map to pieces and buy stronger tools to break bigger things.", "One breakable map, 8 tools, a percent-destroyed counter."),
 "Drawing & word & puzzle": ("Guess the {x}", "Short rounds where players guess or draw {x} things, and wrong answers get a funny punishment.", "50 questions, 8-player rounds, one punishment."),
 "Obby & tower": ("Climb the {x} tower", "A tall {x} climb where falling costs progress and every section plays differently.", "10 sections, checkpoints, a skip product."),
 "Tower defense": ("{x} defense", "Players place {x} units to stop waves, and roll for rarer units between rounds.", "One map, 8 units, 20 waves."),
 "Fighting & shooters": ("{x} arena", "Fast 1v1 or small team fights with {x} weapons, and winners keep a streak everyone can see.", "One arena, 5 weapons, win streaks."),
 "Hide & party": ("{x} hide or hunt", "One player hunts while the rest disguise themselves as objects on a {x} map.", "2 maps, 3-minute rounds, 10 disguises."),
 "Cars & racing": ("{x} race", "Players race through a {x} course where the track itself tries to stop them.", "One course, 6 vehicles, speed upgrades."),
 "Downhill & sleds": ("{x} downhill", "Players slide down a huge {x} slope, collect cash on the way and buy faster rides.", "One slope, 8 rides, a distance leaderboard."),
 "Anime": ("Anime {x}", "The {x} idea with anime-style powers that players roll for and awaken. Use original characters.", "10 powers, one map, 3 bosses."),
 "Survival": ("99 nights of {x}", "A team survives longer and longer nights in a {x} setting, and gathers supplies by day.", "One map, one main threat, 10 nights, revives."),
 "Horror & anomaly": ("Spot what's wrong: {x}", "A normal-looking {x} place where small things change, and missing one sends the player back to the start.", "One looping area, 20 changes, an exit at 8 in a row."),
}

slug = lambda q: re.sub(r"[^a-z0-9]+", "-", q.lower())[:60].strip("-") or "search"
hit = lambda w, text: re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(s|es|ing)?(?![a-z0-9])", text, re.I)

known = lambda w: SYN.get(w) or SYN.get(re.sub(r"s$", "", w)) or []
an = lambda t: re.sub(r"\b([Aa]) (?=[aeiouAEIOU])", r"\1n ", t)

def understand(q):
    """Split what was typed into main words, similar words and searches to run."""
    all_words = re.findall(r"\+?[a-z0-9']+", q.lower())
    main = list(dict.fromkeys(w for w in all_words if w not in FILL and len(w) > 1))[:8] or all_words[:3]
    label = " ".join(main)
    like = []
    for w in main:
        for s in known(w):
            if s not in like and s not in main: like.append(s)
    asks = [label] + ([q] if len(all_words) <= 8 else []) + [label + " game"]
    if len(main) > 1: asks += main[:6] + [" ".join(p) for p in zip(main, main[1:])][:3]
    asks += like[:7]
    return main, like, label, list(dict.fromkeys(a.strip() for a in asks if a.strip()))[:16]

def collect(asks):
    """Ask Roblox's own search. Returns the games and how high each one came up."""
    found, seat = {}, {}
    for i, a in enumerate(asks):
        token = ""
        for pg in range(3 if i == 0 else 1):
            d = bot.get(f"https://apis.roblox.com/search-api/omni-search?searchQuery={urllib.parse.quote(a)}&pageType=all&sessionId={bot.S}" + (f"&pageToken={urllib.parse.quote(token)}" if token else ""), 3)
            for k, g in enumerate(bot.walk(d)):
                u = str(g["universeId"]); f = found.setdefault(u, {"n": 0})
                f["n"] = max(f["n"], g.get("playerCount") or 0)
                f.update(name=g.get("name") or f.get("name") or "?", place=g.get("rootPlaceId") or f.get("place"), v=[g.get("totalUpVotes") or 0, g.get("totalDownVotes") or 0])
                seat[u] = seat.get(u, 0) + ((2 if pg == 0 and k < 20 else 1) if i == 0 else .5)
            token = (d or {}).get("nextPageToken")
            if not token: break
    return found, seat

def baseline(db):
    """How the whole of Roblox moved, from the bot's own scans."""
    at = db.get("at", 0); out = []
    for hours, tol in ((24, 2.5), (168, 13)):
        r = []
        for x in db.get("games", {}).values():
            if x["p"][-1][0] != at or len(x["p"]) < 2: continue
            c = [p for p in x["p"][:-1] if abs((at - p[0]) / 3600 - hours) <= tol and p[1] >= 300]
            if c: r.append(x["p"][-1][1] / c[-1][1])
        out.append((statistics.median(r) if len(r) >= 30 else 1) or 1)
    return out

def scan(q, db):
    main, like, label, asks = understand(q)
    found, seat = collect(asks)
    if len(found) < 5: raise SystemExit("Roblox gave almost no games back. Try again in a few minutes.")
    G = db.get("games", {})
    old = f"s/{slug(q)}.json"; last = set(json.load(open(old, encoding="utf8"))["ids"]) if os.path.exists(old) else set()
    for u in last: seat[u] = seat.get(u, 0) + 2   # what the same search found last time stays in, even if Roblox skips it today
    for u, x in G.items():   # games the bot already tracks count too
        if u not in found and (u in last or any(hit(w, x["name"]) for w in main)):
            found[u] = {"n": x["p"][-1][1], "name": x["name"], "place": x["place"], "v": x.get("v") or [0, 0]}
    note = ""
    if re.search(r"\blike\b", q, re.I):   # "a game like Doors": read that game's own description to see what kind of game it is
        same = sorted([u for u in found if all(hit(w, found[u]["name"]) for w in main)], key=lambda u: -found[u]["n"])[:1]
        g = ((bot.get("https://games.roblox.com/v1/games?universeIds=" + same[0], 3) or {}).get("data") or [{}])[0] if same else {}
        text = " ".join(str(g.get(k) or "") for k in ("name", "description", "description", "genre_l1", "genre_l2"))
        kinds = sorted([(-sum(len(re.findall(r"\b" + re.escape(x), text, re.I)) * (2 if x == w else 1) for x in [w] + SYN[w]), w) for w in SYN if w not in main and hit(w, text)])[:2]
        if kinds:
            kind = kinds[0][1]; note = an(f'{bot.clean(found[same[0]]["name"])} looks like a {kind} game, so this covers {kind} games.')
            more, s2 = collect([w + " game" for _, w in kinds] + [kind] + SYN[kind][:4])
            for u, f in more.items(): found.setdefault(u, f)
            for u, n in s2.items(): seat[u] = seat.get(u, 0) + n
            main, like, label = [kind], SYN[kind] + main, kind
    order = sorted(found, key=lambda u: (-(found[u]["n"] >= 50), -seat.get(u, 0), -found[u]["n"]))[:500]
    det = {}
    for c in bot.chunks(order, 50):
        for g in (bot.get("https://games.roblox.com/v1/games?universeIds=" + ",".join(c), 3) or {}).get("data") or []: det[str(g["id"])] = g
    print("found", len(found), "looked up", len(det), bot.COUNT, flush=True)
    mini = {"games": {}, "scans": 1}
    for u in order:
        f, g, old = found[u], det.get(u, {}), G.get(u, {})
        name, text = f["name"], (g.get("description") or "")[:1500] + " " + (g.get("genre_l1") or "") + " " + (g.get("genre_l2") or "")
        sure = any(hit(w, name) or hit(w, text) for w in main + like)   # the words really are in its name or description
        rel = 3 * sum(bool(hit(w, name)) for w in main) + min(4, 2 * sum(bool(hit(w, name)) for w in like)) + sum(bool(hit(w, text)) for w in main) + min(1.5, .5 * sum(bool(hit(w, text)) for w in like)) + min(3, seat.get(u, 0))
        if rel < 2.5 or not sure and (g or seat.get(u, 0) < 2): continue
        both = sum(any(hit(w, name) or hit(w, text) for w in [m] + known(m)) for m in main if known(m))
        n = g["playing"] if g.get("playing") is not None else f["n"]
        mini["games"][u] = {"p": [p for p in old.get("p", []) if p[0] < bot.NOW] + [[bot.NOW, n]], "seen": 0, "name": name, "place": f.get("place"), "v": f["v"], "both": both,
                            "made": (g.get("created") or "")[:10] or old.get("made", ""), "vis": g.get("visits") or old.get("vis") or 0, "looked": bot.NOW if g else old.get("looked", 0)}
    rows = bot.rate(mini, baseline(db))
    parts, partly = [m for m in main if known(m)], False
    if len(parts) > 1:   # "anime cafe" should mean games that are both, if there are enough of them
        full = [r for r in rows if mini["games"][r["u"]]["both"] >= 2]
        if sum(r["players"] >= 50 for r in full) >= 6: rows = full
        else: partly = True
    label = " ".join((parts or main)[:2])
    return q, main, label, rows, trends(db), partly, note

def trends(db):
    """Which themes new games are winning with across all of Roblox, from the last big scan."""
    if not db.get("at"): return {}
    keep, bot.NOW = bot.NOW, db["at"]
    rows = bot.rate(db); bot.NOW = keep
    out = {}
    for r in rows:
        if (r["age"] or 999) <= 75 and r["players"] >= 500 and (r["like"] or 0) >= 75 and r["stage"] not in ("Seasonal", "Cooling"):
            for t in r["themes"]: out.setdefault(t, []).append(r)
    return out

def why(r):
    w = []
    if r["day"] and r["day"] >= 20: w.append(f'up {r["day"]}% in 24 hours')
    if r["week"] and r["week"] >= 40: w.append(f'up {r["week"]}% in a week')
    if r["age"] and r["age"] <= 60: w.append(f'only {r["age"]} days old')
    if r["per"] and r["per"] >= 3: w.append("very busy for how few visits it has")
    return ", ".join(w)

def report(q, main, label, rows, tr, partly=False, note=""):
    live = [r for r in rows if r["players"] >= 50]
    big = sorted(live, key=lambda r: -r["players"])
    hot = [r for r in live if r["players"] >= 100 and r["stage"] not in ("Cooling", "Seasonal") and ((r["day"] or 0) >= 20 or (r["week"] or 0) >= 40 or ((r["age"] or 999) <= 60 and ((r["per"] or 0) >= 1 or r["players"] >= 5000) and (r["like"] or 0) >= 75))]
    hot = sorted(hot, key=lambda r: -r["score"])[:8]
    total = sum(r["players"] for r in live); top3 = sum(r["players"] for r in big[:3])
    fresh = [r for r in live if (r["age"] or 999) <= 60 and r["players"] >= 500]
    say = []
    if note: say.append(note)
    if partly: say.append(f"Hardly any game mixes {' and '.join(m for m in main if known(m))}, so the lists also show games that match only one of them. The mix itself looks open.")
    if not live: say.append("Nothing with 50 or more players matched. Try a simpler word, like horror or tycoon.")
    elif len(live) < 8: say.append(f"Only {len(live)} matching {'game has' if len(live) == 1 else 'games have'} 50 or more players. That can mean an open gap or low demand, so test it small first.")
    elif total and top3 / total > .7: say.append(f"The top 3 games hold {100 * top3 / total:.0f}% of the players, so a straight copy of them will struggle.")
    else: say.append("Players are spread over many games, so there is room for another good one.")
    if len(fresh) >= 3: say.append(f"{len(fresh)} games under 60 days old already have 500 or more players, so new games are breaking through right now.")
    elif fresh: say.append(f"{'Only 1 game' if len(fresh) == 1 else 'Only 2 games'} under 60 days old passed 500 players, so new games can work but it's not a wave.")
    elif live: say.append("No game under 60 days old has 500 players, so there is no new wave here at the moment.")
    stop = FILL | set(main) | {"rng", "alpha", "beta", "upd", "update", "part", "chapter", "season", "vs", "not", "no", "all", "out", "up", "but", "one", "santa", "christmas", "mode", "free"}
    words = {}
    for r in big[:80]:
        for w in set(re.findall(r"[a-z]{3,}", r["game"].lower())) - stop: words.setdefault(w, []).append(r["players"])
    hooks = sorted([(w, len(v), sum(v)) for w, v in words.items() if len(v) >= 2], key=lambda x: -x[1] * math.log10(10 + x[2]))[:8]
    ideas = []
    if hot:
        h = hot[0]
        ideas.append(dict(title=f'Your own spin on {h["game"]}', what=f'It has {h["players"]:,} players' + (f' and is {why(h)}' if why(h) else "") + ". Play it for 20 minutes, keep the one thing that makes you want another round, and change the setting, the goal and the look.",
                          first="Just that one core loop, finished well, on one small map.", proof=[h], copies=None))
    own = {t for t, r in bot.TH if r.search(label)}
    pool = []
    for t, (title, what, first) in MIX.items() if live else ():
        if t in own: continue
        g = [r for r in tr.get(t, []) if r["u"] not in {x["u"] for x in hot[:1]} and (t != "For animals / eggs / pets" or re.search(r"egg|pet|animal|dino|hatch|tame", r["game"], re.I))]
        if len(g) < 2: continue
        same = [r for r in live if t in r["themes"]]
        heat = math.log10(1 + sum(r["players"] for r in g)) * min(1.5, .7 + len(g) / 12)
        pool.append((heat / (1 + len(same) / max(6, len(live) / 8)), t, title, what, first, g, len(same)))
    X = label
    up = lambda s: s[:1].upper() + s[1:]
    for _, t, title, what, first, g, n in sorted(pool, reverse=True)[:4]:
        ideas.append(dict(title=up(an(title.format(x=X))), what=an(what.format(x=X)), first=first, proof=sorted(g, key=lambda r: -r["score"])[:3], copies=n, theme=t))
    slim = lambda r: {k: r[k] for k in ("place", "u", "game", "players", "per", "day", "week", "like", "age", "stage")} | {"why": why(r)}
    for i in ideas: i["proof"] = [slim(r) for r in i["proof"]]
    brief = lambda L: "; ".join(f'{r["game"]} ({r["players"]:,} players, {r["per"]} per 1K visits, {r["like"]}% likes, {r["age"]} days old)' for r in L)
    prompt = (f'I want to make this kind of Roblox game: "{q}". My trend scout just scanned Roblox. Most popular now: {brief(big[:6])}. Blowing up: {brief(hot[:6]) or "nothing yet"}. '
              "Give me 5 original ideas I can build alone, say how many copies of each already exist, and tell me which one you would start with.")
    return dict(q=q, at=bot.NOW, count=len(live), total=total, say=say, popular=[slim(r) for r in big[:8]], hot=[slim(r) for r in hot], hooks=hooks, ideas=ideas, prompt=prompt, ids=[r["u"] for r in big[:150]])

def site():
    os.makedirs("site/s", exist_ok=True); L = []
    for f in ("index.html", "app.js", "games.json"):
        if os.path.exists(f): shutil.copy(f, "site/" + f)
    for f in glob.glob("s/*.json"):
        d = json.load(open(f, encoding="utf8")); shutil.copy(f, "site/s/")
        L.append(dict(q=d["q"], at=d["at"], s=os.path.basename(f)[:-5]))
    json.dump(sorted(L, key=lambda x: -x["at"])[:12], open("site/s/index.json", "w"))

if __name__ == "__main__":
    if sys.argv[1:] == ["site"]: site(); raise SystemExit
    q = re.sub(r"\s+", " ", re.sub(r"^\s*scan\s*:", "", os.environ.get("ASK", ""), flags=re.I)).strip()[:120]
    if not q: raise SystemExit("Nothing to look for. Type a kind of game after Scan:")
    bot.STOP = time.time() + 240
    db = json.load(open("data.json", encoding="utf8")) if os.path.exists("data.json") else {}
    out = report(*scan(q, db))
    os.makedirs("s", exist_ok=True)
    json.dump(out, open(f"s/{slug(q)}.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"slug={slug(q)}\n")
    print("done:", out["count"], "games,", len(out["hot"]), "blowing up,", len(out["ideas"]), "ideas")
