"""The player's actions of the code mod, played through Meitou's control channel in a running test game:
    DRIVE=tools/meitou/drive_actions.py tools/meitou/run.sh <name>     (run.sh passes the control folder as the argument)
Surgery (amputation and butchery from the right-click menu), a treaty asked of a ruler (diplomacy), a gang's head killed (fates).
It only plays; what came of it is read from kmm_meitou.log. Debug aids used: tp, give, spawn-at, kill, heal."""
import json
import sys
import time
from pathlib import Path

CTL = Path(sys.argv[1])
ONLY = sys.argv[2:] or ["surgery", "diplomacy", "fates"]
N = [time.time_ns()]


def c(cmd: str, wait: float = 60):
    """One command; its reply's data, or None (the reply is printed either way, cut short)."""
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
                r = json.loads(line)
                print(f"> {cmd}\n  {line[len(key):][:420]}", flush=True)
                return r.get("data") if r.get("ok") else None
        time.sleep(0.05)
    print(f"> {cmd}\n  no reply in {wait} s", flush=True)
    return None


def people(limit=200, radius=None):
    d = c(f"world --kind character --limit {limit}" + (f" --radius {radius}" if radius else ""))
    if isinstance(d, dict):
        d = d.get("entities") or d.get("items") or d.get("characters") or next((v for v in d.values() if isinstance(v, list)), [])
    return d or []


def here():
    d = c("state") or {}
    p = d.get("player") or {}
    return p.get("id"), p.get("x"), p.get("z")


def at(e):
    p = e.get("pos") or e.get("position") or [e.get("x"), e.get("z")]
    return (p[0], p[-1]) if isinstance(p, list) else (p.get("x"), p.get("z"))


def find(name, tries=6):
    for _ in range(tries):
        for e in people():
            if e.get("name") == name:
                return e
        time.sleep(2)
    return None


def menu(target: str, row: str) -> bool:
    c(f"camera focus {target}")
    time.sleep(1.5)
    d = c(f"entity-screen {target}") or {}
    xy = d.get("center")
    if not xy:
        return False
    x, y = (xy[0], xy[1]) if isinstance(xy, list) else (xy["x"], xy["y"])
    c(f"press {x:.0f} {y:.0f} --button right")
    time.sleep(1.2)
    rows = c("ui-tree") or []
    print("  rows:", [w.get("label") for w in rows][:40])
    hit = next((w for w in rows if w.get("label") == row), None)
    if hit is None:
        c(f"release {x:.0f} {y:.0f} --button right")
        return False
    rx, ry, rw, rh = hit["rect"]
    c(f"release {rx + rw / 2:.0f} {ry + rh / 2:.0f} --button right")
    time.sleep(2)
    return True


def surgery():
    me, x, z = here()
    c(f"select {me}")
    for row in ("Amputate left leg", "Butcher"):
        d = c(f'spawn-at {x + 12:.0f} {z + 12:.0f} "Dust Bandit" --ko') or {}
        target = d.get("id") if isinstance(d, dict) else None
        if not target:
            continue
        time.sleep(1)
        print(f"  {row}: {'chosen' if menu(target, row) else 'no such row'}")


def diplomacy():
    me, _, _ = here()
    c(f"select {me}")
    c('give "Envoy\'s Seal"')
    for town, ruler in (("Blister Hill", "Holy Lord Phoenix"), ("Admag", "Esata the Stone Golem")):
        c(f'tp "{town}"')
        time.sleep(15)
        e = find(ruler)
        if e is None:
            print(f"  {ruler} not found at {town}")
            continue
        x, z = at(e)
        c(f"tp {x + 15:.0f} {z:.0f}")
        time.sleep(4)
        c(f"look talk {e['id']}")
        for _ in range(60):
            d = c("dialogue") or {}
            if d.get("open"):
                choices = [(k.get("text") if isinstance(k, dict) else k) for k in d.get("choices") or []]
                want = [i for i, t in enumerate(choices) if any(w in t.lower() for w in ("treat", "pact of non", "trade agreement", "alliance"))]
                if choices:
                    c(f"dialogue choose {want[0] if want else 0}")
            elif _ > 25:
                break
            time.sleep(1)
        c("dialogue end")


def fates():
    c('tp "Dust King Tower"')
    time.sleep(15)
    e = find("Dust King")
    if e is None:
        print("  the Dust King is not at his tower")
        return
    c(f"kill --id {e['id']}")
    time.sleep(5)


c("heal")
for part in ONLY:
    print(f"== {part}", flush=True)
    try:
        {"surgery": surgery, "diplomacy": diplomacy, "fates": fates}[part]()
    except Exception as e:
        print(f"  {part} stopped: {type(e).__name__}: {e}", flush=True)
