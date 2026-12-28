"""The player's actions of the code mod, played through Meitou's control channel in a running test game:
    DRIVE=tools/meitou/drive_actions.py tools/meitou/run.sh <name>   (run.sh passes the control folder as the argument)
Start it from a new game: an unattended squad starves on day 3.
A fight lost to a lone chief who then dies (nemesis), a quiet season bought from a ruler (truce), a treaty asked of him (diplomacy), a shop
bought empty (economy), a gang's head killed (fates), the acts on a downed body from the right-click menu (violence), a paid job at a
workbench (work), an expedition met at its home with the relic (relic), then a stay in a town among its people (stay).
After the hours (AFTER=veterans of run.sh): the bar of a town that lost men in a siege, and who sits there (veterans).
PARTS="economy fates" in the environment plays only those.
It only plays; what came of it is read from kmm_meitou.log. Debug aids used: tp, give, spawn-at, kill, heal."""
import json
import os
import re
import sys
import time
from pathlib import Path

TARGET = sys.argv[1]
ONLY = os.environ.get("PARTS", "nemesis economy fates violence work relic truce diplomacy stay").split()
_TCP = None
if TARGET.isdigit():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ctl_tcp import TcpCtlClient
    _TCP = TcpCtlClient(int(TARGET))
    KMM_LOG = Path(os.environ.get("KMM_LOG_DIR", ".")) / "kmm_meitou.log"
else:
    CTL = Path(TARGET)
    KMM_LOG = CTL.parent / "kmm_meitou.log"
N = [time.time_ns()]


def c(cmd: str, wait: float = 60, show: bool = True):
    """One command; its reply's data, or None (the reply is printed either way, cut short)."""
    if _TCP is not None:
        if _TCP.disconnected:
            raise SystemExit(0)
        line = _TCP.send_raw(cmd, wait=wait)
        if not line:
            if _TCP.disconnected:
                print(f"> {cmd}\n  control port closed (engine exited)", flush=True)
                raise SystemExit(0)
            print(f"> {cmd}\n  no reply in {wait} s", flush=True)
            return None
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            print(f"> {cmd}\n  truncated json ({len(line)} chars)", flush=True)
            return None
        if show or not r.get("ok"):
            print(f"> {cmd}\n  {line[:420]}", flush=True)
        return r.get("data") if r.get("ok") else None
    N[0] += 1
    cid = str(N[0])
    end = time.time() + wait
    while (CTL / "cmd").exists():
        if time.time() > end:
            print(f"> {cmd}\n  the channel does not take commands")
            return None
        time.sleep(0.05)
    tmp = CTL / f".d{cid}"
    tmp.write_text(f"{cid} {cmd}\n", encoding="utf8", newline="\n")
    tmp.rename(CTL / "cmd")
    key = f'{{"id":{cid},'
    while time.time() < end:
        for line in reversed((CTL / "out").read_text(encoding="utf8", errors="replace").splitlines()[-400:]):
            if line.startswith(key):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    print(f"> {cmd}\n  truncated json ({len(line)} chars)", flush=True)
                    return None
                if show or not r.get("ok"):
                    print(f"> {cmd}\n  {line[len(key):][:420]}", flush=True)
                return r.get("data") if r.get("ok") else None
        time.sleep(0.05)
    print(f"> {cmd}\n  no reply in {wait} s", flush=True)
    return None


def people(limit=400, radius=4000):
    d = c(f"world --near {ME} --radius {radius} --kind character --limit {limit}", show=False)
    if isinstance(d, dict):
        d = d.get("entities") or d.get("items") or d.get("characters") or next((v for v in d.values() if isinstance(v, list)), [])
    return d or []


ME = "c:0.0"


def go(where: str):
    """Teleports our man. One who sits in a cage stays there (a town's guards jail him for his bounty): then a fresh man joins at the goal."""
    global ME
    said = (c(f"tp {where}") or {}).get("text") or ""
    goal = re.search(r"to (-?\d+), (-?\d+)", said)
    if not goal:
        return None
    x, z = int(goal[1]), int(goal[2])
    time.sleep(1.5)
    me = next((q for q in people(radius=60) if q.get("id") == ME), None)
    if me and abs(at(me)[0] - x) + abs(at(me)[1] - z) < 600:
        return said
    print(f"  {ME} did not move: {me and (me.get('state'), me.get('task'), me.get('position'))}", flush=True)
    new = c(f'spawn-at {x} {z} "Dust Bandit" --race Greenlander --faction player') or {}
    if new.get("id"):
        ME = new["id"]
        picked()
        c("maxstats")
        c("heal")
    return said


def unstuck():
    """Someone met on the road speaks to our man: the window pauses the game, and no order works until it is closed."""
    for _ in range(6):
        d = c("state", show=False) or {}
        if d.get("screen") != "dialogue" and not d.get("paused"):
            return
        talk = c("dialogue", show=False) or {}
        print(f"  a talk is closed: {talk.get('speaker')}: {talk.get('text')}", flush=True)
        c("dialogue end", show=False)
        c(f"speed {d.get('speed') or 1}", show=False)
        time.sleep(0.5)


def picked(note=""):
    """Select our man and say whether the selection holds."""
    unstuck()
    c(f"select {ME}")
    for _ in range(20):
        d = c("state", show=False) or {}
        if d.get("selected"):
            return d["player"]["x"], d["player"]["z"]
        time.sleep(0.5)
    print(f"  no selection {note}")
    return None


def at(e):
    p = e.get("pos") or e.get("position") or [e.get("x"), e.get("z")]
    return (p[0], p[-1]) if isinstance(p, list) else (p.get("x"), p.get("z"))


def find(name, tries=6):
    for _ in range(tries):
        for e in people():
            if e.get("name") == name:
                return e
        time.sleep(2)
    print("  near:", sorted({e.get("name") for e in people() if not e.get("animal")})[:60])
    return None


def menu(target: str, row: str) -> bool:
    c(f"camera focus {target}")
    time.sleep(1.5)
    picked("before the menu")
    d = c(f"entity-screen {target}") or {}
    xy = d.get("center")
    if not xy:
        return False
    x, y = (xy[0], xy[1]) if isinstance(xy, list) else (xy["x"], xy["y"])
    c(f"press {x:.0f} {y:.0f} --button right")
    time.sleep(1.2)
    rows = c("ui-tree", show=False) or []
    print("  rows:", [w.get("label") for w in rows if "context" in w.get("id", "")])
    hit = next((w for w in rows if (w.get("label") or "").startswith(row)), None)
    if hit is None:
        c(f"release {x:.0f} {y:.0f} --button right")
        return False
    rx, ry, rw, rh = hit["rect"]
    c(f"release {rx + rw / 2:.0f} {ry + rh / 2:.0f} --button right")
    time.sleep(2)
    return True


def press_button(label: str) -> bool:
    """A button of an open window by the start of its label."""
    rows = c("ui-tree", show=False) or []
    hit = next((w for w in rows if (w.get("label") or "").startswith(label)), None)
    if hit is None:
        print(f"  no button {label}; on screen:", [w.get("label") for w in rows if w.get("label")][-40:])
        return False
    return c(f'ui-click --index {hit["i"]}') is not None


def violence():
    """The player's acts on a downed stranger: Disarm, Organ Harvesting, Execution (a limb, then a life)."""
    for row, button in (("Disarm", None), ("Harvest Organs", None), ("Violence", "Left Leg"), ("Violence", "Execute")):
        here = picked()   # he walks to each victim: the next lies beside where he stands now
        if here is None:
            continue
        x, z = here
        d = c(f'spawn-at {x + 25:.0f} {z + 25:.0f} "Dust Bandit" --ko --race Greenlander --faction "Dust Bandits"') or {}
        target = d.get("id") if isinstance(d, dict) else None
        if not target:
            continue
        time.sleep(1)
        done = menu(target, row) and (button is None or press_button(button))
        print(f"  {row} {button or ''}: {'chosen' if done else 'no such row'}")
        c("speed 5")
        time.sleep(20)
        c("speed 1")
        unstuck()
        print("  after:", next((q for q in people(radius=200) if q.get("id") == target), "gone"), flush=True)


def work():
    """A paid job: a workplace of a town is clicked, its window says Get a job; the pay of an hour is read from the purse."""
    words = ("bench", "smith", "farm", "oven", "loom", "still", "mill", "furnace", "processor", "refin", "field", "fabric", "stove", "maker")
    for town in ("Admag", "Heng", "Stack", "Blister Hill"):
        picked()
        go(f'"{town}"')
        time.sleep(12)
        d = c(f"world --near {ME} --radius 2000 --kind building --limit 100", show=False) or {}
        places = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), [])
        places = [b for b in places if any(w in (b.get("name") or "").lower() for w in words)]
        print(f"  {town}, workplaces:", sorted({b["name"] for b in places}), flush=True)
        if any(hired(b) for b in places[:8]):
            return


def hired(b):
    """Takes the job at the building `b`, works three hours and prints the purse."""
    bx, bz = at(b)
    picked()
    go(f"{bx + 10:.0f} {bz:.0f}")
    c(f"camera focus {bx:.0f} {bz:.0f}")
    time.sleep(1.5)
    xy = (c(f"entity-screen \"{b['id']}\"", show=False) or {}).get("center")   # ids of town buildings hold spaces
    if not xy:
        return False
    sx, sy = (xy[0], xy[1]) if isinstance(xy, list) else (xy["x"], xy["y"])
    c(f"press {sx:.0f} {sy:.0f}", show=False)
    c(f"release {sx:.0f} {sy:.0f}", show=False)
    time.sleep(1)
    if not press_button("Get a job"):
        return False
    purse = (c("observe --brief", show=False) or {}).get("money")
    c("pause")
    for _ in range(4):
        c("step 2455", wait=600, show=False)   # three hours in all; the engine takes 3000 ticks at most
    print(f"  {b.get('name')}: the purse {purse} ->", (c("observe --brief", show=False) or {}).get("money"), flush=True)
    c("speed 1")
    return True


RULERS = (("Admag", "Esata the Stone Golem"), ("Blister Hill", "Holy Lord Phoenix"))


def truce():
    """Without the envoy's seal the same rulers sell a quiet season: the campaigns of that power wait while it is paid."""
    c("money 10000")
    for town, ruler in RULERS:
        audience(town, ruler, ("here. ",))


def diplomacy():
    picked()
    c('give "Envoy\'s Seal"')
    c("money 200000")
    for town, ruler in RULERS:
        audience(town, ruler, ("pact of non", "done. (", "treaties"))


def audience(town, ruler, wants):
    """Our man goes to the ruler and talks: the first choice that holds one of `wants` (in their order), else the last one."""
    picked()
    go(f'"{town}"')
    time.sleep(15)
    e = find(ruler)
    if e is None:
        print(f"  {ruler} not found at {town}")
        return
    x, z = at(e)
    picked()
    go(f"{x + 15:.0f} {z:.0f}")
    time.sleep(4)
    c(f"camera focus {ME}")   # a talk is dropped when the camera is more than 9216 units away
    time.sleep(1)
    c(f"look talk {e['id']}")
    c("speed 5")   # the ruler sits upstairs: the walk is long
    was = None
    for k in range(150):
        d = c("dialogue", show=False) or {}
        if d.get("open"):
            said, choices = d.get("text"), d.get("choices") or []
            if (said, choices) != was:
                print(f"  {d.get('speaker')}: {said}  {choices}", flush=True)
                was = (said, choices)
            if choices:
                want = [i for w in wants for i, s in enumerate(choices) if w in s.lower()]
                c(f"dialogue choose {want[0] if want else len(choices) - 1}")
        elif was:
            break
        elif k % 15 == 0:
            near = {q["id"]: q for q in people()}
            print("  walk:", *[(q["name"], q["task"], q["position"], q["distance"]) for q in (near.get(ME), near.get(e["id"])) if q])
        time.sleep(1)
    c("speed 1")
    c("dialogue end")


def fates():
    picked()
    go('"Dust King Tower"')
    time.sleep(15)
    e = find("Dust King")
    if e is None:
        print("  the Dust King is not at his tower")
        return
    c(f"kill --id {e['id']}")
    time.sleep(5)


def logged(what: str) -> bool:
    return KMM_LOG.exists() and what in KMM_LOG.read_text(encoding="utf8", errors="replace")


def near(kind: str, radius=4000):
    d = c(f"observe --radius {radius} --full", show=False) or {}
    return (d.get("nearby") or {}).get(kind) or []


def nemesis():
    """Our man, with the stats of a beginner, is beaten by a lone chief until one is remembered as a rival; then that rival dies."""
    for k in range(8):
        here = picked()
        if here is None:
            continue
        c(f'tp "{("Squin", "The Hub")[k % 2]}"')
        time.sleep(6)
        here = picked()
        if here is None:
            continue
        side = ("hostile", "Dust Bandits")[k % 2]
        foe = c(f'spawn-at {here[0] + 40:.0f} {here[1] + 40:.0f} "Dust Boss" --aggro --race Greenlander --faction "{side}"') or {}
        print(f"  foe: {foe.get('name')} of {foe.get('faction')}", flush=True)
        if not foe.get("id"):
            continue
        c(f"order attack {foe['id']}")
        c("speed 5")
        for _ in range(45):
            time.sleep(1)
            unstuck()
            me = next((q for q in people(radius=60) if q.get("id") == ME), {})
            if me.get("state") in ("ko", "dead", "down") or logged("nemesis decision born"):
                break
        time.sleep(3)
        c("speed 1")
        print("  after the fight:", {q: me.get(q) for q in ("state", "inCombat", "task")}, "born:", logged("nemesis decision born"), flush=True)
        if logged("nemesis decision born"):
            c(f"kill --id {foe['id']}")
            c("speed 5")
            time.sleep(25)   # the burial is read in the next hour step
            c("speed 1")
        picked()
        c(f"wake --id {ME}")
        c("heal")
        if logged("nemesis decision born"):
            return
        c(f"kill --id {foe['id']}")


def economy():
    picked()
    go('"Admag"')
    time.sleep(12)
    c("money 200000")
    for e in near("traders")[:4]:
        x, z = at(e)
        picked()
        go(f"{x + 8:.0f} {z:.0f}")
        c(f"trade open {e['id']}")
        c("speed 5")
        d = None
        for _ in range(40):
            time.sleep(1)
            unstuck()
            d = c("trade", show=False)
            if d:
                break
        if not d:
            print(f"  {e.get('name')}: no window")
            continue
        # one name covers pieces of several grades, so only goods with one price are compared; the cheapest first, the pack is small
        def prices(stock):
            seen = {}
            for i in stock:
                seen.setdefault(i["record"], set()).add(i["unitPrice"])
            return {k: v.pop() for k, v in seen.items() if len(v) == 1}
        was, purse = prices(d["stock"]), d["playerMoney"]
        names = {i["record"]: i["name"] for i in d["stock"]}
        print(f"  {d['traderName']} before: { {names[k]: v for k, v in list(was.items())[:14]} }", flush=True)
        food = ("bread", "ration", "foodcube", "meatwrap", "fish", "gohan", "dustwich", "chewstick", "cactus", "curry", "meat", "soup")
        for i in sorted(d["stock"], key=lambda i: (not any(w in i["name"].lower() for w in food), i["unitPrice"]))[:14]:
            c(f"trade buy {i['name']} {max(1, min(i['qty'], 5))}", show=False)
        time.sleep(3)
        d = c("trade", show=False) or {"stock": [], "playerMoney": purse}
        print("  paid:", purse - d["playerMoney"], "prices moved:",
              {names[k]: (was[k], v) for k, v in prices(d["stock"]).items() if k in was and was[k] != v}, flush=True)
        c("trade close")
    c("speed 1")


def relic():
    """The hours run until an expedition is home with a relic; our man goes there, so that its leader comes into the world."""
    c("pause")
    for _ in range(4 * 24 * 5):
        if logged("champion=True"):
            break
        c("step 818", wait=600, show=False)
    c("speed 1")
    home = [line for line in KMM_LOG.read_text(encoding="utf8", errors="replace").splitlines() if "champion=True at " in line]
    if not home:
        print("  no relic came home in 5 days")
        return
    x, z = home[-1].split(" at ")[1].split()[:2]
    picked()
    c("heal")
    go(f"{x} {z}")
    for _ in range(60):
        unstuck()
        if logged("relic_carry"):
            break
        time.sleep(1)
    print("  carried:", logged("relic_carry"))


def veterans():
    """Our man goes to each town whose veterans sit in the bar by the log of this run; they are told by the name or a lost limb."""
    text = KMM_LOG.read_text(encoding="utf8", errors="replace")
    made = re.findall(r"acted SpawnPlatoon veterans (\d+) of (.+?) size=(\d+)", text)
    towns = list(dict.fromkeys([t for _, t, _ in made] + re.findall(r"acted veterans sit in the bar of (.+)", text)))
    print("  squads made:", made, "towns:", towns, flush=True)
    for town in towns[:4]:
        picked()
        if go(f'"{town.strip()}"') is None:
            continue
        time.sleep(15)
        seen = people(radius=6000)
        ours = [e for e in seen if not e.get("animal") and ("veteran" in str(e.get("name")).lower() or ((e.get("worstLimb") if e.get("worstLimb") is not None else e.get("minLimb")) if (e.get("worstLimb") is not None or e.get("minLimb") is not None) else 1) <= 0.05)]
        print(f"  {town}: {len(seen)} people, veterans:", [(e.get("name"), e.get("task"), e.get("position")) for e in ours], flush=True)
        if not ours:
            print("    names:", sorted({str(e.get("name")) for e in seen if not e.get("animal")})[:60], flush=True)


def stay():
    picked()
    go('"Admag"')
    time.sleep(8)
    c("heal")
    for _ in range(4):
        c('give "Foodcube" 10')


for _ in range(60):   # a fresh load fills its world for about 300 ticks
    if (c("state", show=False) or {}).get("tick", 0) > 300:
        break
    time.sleep(1)
ME = (c("observe --brief", show=False) or {}).get("lead") or ME   # a loaded game may number him anew
picked()
c("heal")
for part in ONLY:
    print(f"== {part}", flush=True)
    try:
        if part == next((q for q in ONLY if q != "nemesis"), None):   # the fight before it is lost on purpose
            picked()
            c("maxstats")
        {"nemesis": nemesis, "truce": truce, "violence": violence, "work": work, "diplomacy": diplomacy, "economy": economy, "fates": fates, "relic": relic, "veterans": veterans, "stay": stay}[part]()
    except Exception as e:
        print(f"  {part} stopped: {type(e).__name__}: {e}", flush=True)
