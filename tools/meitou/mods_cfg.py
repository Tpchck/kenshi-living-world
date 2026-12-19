"""The load order of the Meitou game (docs/decisions/0019): build/meitou_mods.cfg, given to Meitou with --mods-cfg.

Kenshi's own data/mods.cfg is read, never written. From the installed order:
- mods named in rules/meitou.json "drop" go (they change nothing on Meitou: a plugin, Lua or shader it does not use, or records all covered by later mods);
- a plugin mod with a port (rules/meitou.json "ports": original .mod -> Workshop id of the port) stays only when the port is
  installed, the port right below it (Meitou's rule for ports); without the port a mod with no records goes too;
- code mods written for Meitou, with no original ("add": .mod -> Workshop id), come after all of them when subscribed;
- KMM_Meitou is last.
A plugin mod without records that no rule names stops the run: it must be decided, not carried along.
--settings also puts the "settings" of the rules (a code mod's setting that must fit our world) into Meitou's meitou.user.json: only where
the player has set none, and only while no game runs (the game writes that file).
usage: python -I -X utf8 tools/meitou/mods_cfg.py [--out FILE] [--settings]
"""
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import kmod  # noqa: E402

STEAM = Path(os.environ.get("KMM_STEAMAPPS", r"C:\Program Files (x86)\Steam\steamapps"))
KENSHI, WORKSHOP = STEAM / "common" / "Kenshi", STEAM / "workshop" / "content" / "233860"
USER_JSON = Path(os.environ.get("MEITOU_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", ".")) / "Meitou") / "meitou.user.json"   # as the engine finds it


def folders() -> dict:
    """.mod file name -> its folder; a mod in Kenshi/mods wins over the Workshop's of the same name, as in the game."""
    loc = {}
    for base in (WORKSHOP, KENSHI / "mods"):
        for d in base.iterdir() if base.exists() else ():
            if d.is_dir():
                for f in d.glob("*.mod"):
                    loc[f.name] = d
    return loc


def port_name(wid: str):
    d = WORKSHOP / wid
    found = sorted(d.glob("*.mod")) if d.is_dir() else []
    return found[0].name if found else None


def generate():
    rules = json.loads((ROOT / "rules" / "meitou.json").read_text(encoding="utf8"))
    drop, ports = rules["drop"], rules["ports"]
    order = [x.strip() for x in (KENSHI / "data" / "mods.cfg").read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    loc, out, gone, missing_ports, undecided = folders(), [], [], [], []
    for m in order:
        if m in drop or m in ("KMM_Meitou.mod", "KMM_TexFix.mod"):
            gone.append(m)
            continue
        d = loc.get(m)
        plugin = d is not None and next(d.rglob("*.dll"), None) is not None
        empty = plugin and not kmod.read(d / m, strict=False).items
        if m in ports:
            port = port_name(ports[m])
            if port:
                out += [m, port]
                continue
            missing_ports.append(m)
            if empty:
                gone.append(m)
                continue
        elif empty:
            undecided.append(m)
        out.append(m)
    for m, wid in rules["add"].items():
        if port_name(wid) == m:
            out.append(m)
        else:
            missing_ports.append(m)
    if "KMM_TexFix.mod" in loc:
        out.append("KMM_TexFix.mod")
    out.append("KMM_Meitou.mod")
    return out, gone, missing_ports, undecided, [m for m in out if m not in loc]


def keep_settings(config: dict, ours: dict) -> list:
    """Our values laid under the player's own in config["modSettings"]; what was added, as "mod.setting"."""
    saved, added = config.setdefault("modSettings", {}), []
    for mod, values in ours.items():
        for key, value in values.items():
            if key not in saved.get(mod, {}):
                saved.setdefault(mod, {})[key] = value
                added.append(f"{mod}.{key}")
    return added


def write_settings(path=USER_JSON) -> list:
    ours = json.loads((ROOT / "rules" / "meitou.json").read_text(encoding="utf8"))["settings"]
    if not path.exists():   # Meitou writes it at its first close
        return []
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    added = keep_settings(config, ours)
    if added:
        tmp = path.with_suffix(".kmm")
        tmp.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf8", newline="\r\n")
        os.replace(tmp, path)
    return added


def main(argv) -> int:
    target = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "build" / "meitou_mods.cfg"
    out, gone, missing_ports, undecided, absent = generate()
    if undecided or absent:
        print("undecided plugin mods (add to rules/meitou.json):", undecided, "| not installed:", absent)
        return 1
    target.write_text("\n".join(out) + "\n", encoding="utf8", newline="\n")
    print(f"{target}: {len(out)} mods, {len(gone)} dropped, {len(missing_ports)} with a port not subscribed: {', '.join(missing_ports) or '-'}")
    if "--settings" in argv:
        print("settings put into meitou.user.json:", ", ".join(write_settings()) or "none, all there")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
