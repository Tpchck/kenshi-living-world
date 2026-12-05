r"""KMM_Vram particles: what the Particle Universe systems of the enabled mods cost, and lighter copies of the heavy ones.

Scripts (.pu) are read from the enabled mods in mods.cfg order, vanilla first. kenshi.log shows that a template defined twice
is replaced ("Particle System template 'X' already exists; old template deleted"), and the KPM_Performance_Particles mod
already relies on that for 93 vanilla systems. So a system written again under its own name in a file of KMM_Vram (the last
resource path) replaces the winner; no third-party file is edited. The copies go to build/KMM_Vram/particles/scripts/KMM_Vram_<system>.pu.

Cost estimate per technique: live = min(visual_particle_quota, sum over emitters of emission_rate x time_to_live) (a dynamic value
counts as its average, a curve as its largest control point); screen cost proxy = live x width x height. These are estimates from
the scripts, not a GPU measurement.
Reduced: the systems listed in rules particles.systems get visual_particle_quota x quota_scale and every emission_rate x rate_scale;
a default_particle_width/height above big_size gets x big_size_scale. Combat effects are not listed.
Order proof (kenshi.log 30.11): the group Particles parses every .pu of every location in location order, duplicates included; the
later one logs "template 'X' already exists; old template deleted" (True-TORNADO: vanilla at line 4510, KPM at 7324, replaced at
7333). KMM_Vram is the last mod with a Particles location (its textures folder is the last one, line 2389), so its scripts parse last.
Sign in the normal log: "Parsing script KMM_Vram_<system>.pu" and the "already exists; old template deleted" line for the system.
A file without .pu (vanilla Ash-Flakes_CameraCover) is never parsed, so it is no template and has no copy.
python -I -X utf8 tools/vram/particles.py [--out DIR]  -> prints the report, writes the scripts"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402

NUM = r"-?\d+(?:\.\d+)?"


def blocks(text, head_rx):
    """Yield (name, start, end) of every `<head> name { ... }` block (end after the closing brace); nested blocks are inside."""
    for m in re.finditer(head_rx, text, re.M):
        i = text.find("{", m.end())
        if i < 0:
            continue
        d, j = 0, i
        while j < len(text):
            c = text[j]
            if c == "{":
                d += 1
            elif c == "}":
                d -= 1
                if d == 0:
                    break
            j += 1
        yield m.group(1), m.start(), j + 1


def value_of(text, key):
    """Average of a numeric property: `key 12`, or `key dyn_x { min a max b | control_point t v ... }`; None when absent."""
    m = re.search(r"^\s*" + key + r"\s+(" + NUM + r")\s*$", text, re.M)
    if m:
        return float(m.group(1))
    m = re.search(r"^\s*" + key + r"\s+(\w+)", text, re.M)
    if not m:
        return None
    i = text.find("{", m.end())
    if i < 0:
        return None
    d, j = 0, i
    while j < len(text):
        d += text[j] == "{"
        d -= text[j] == "}"
        if d == 0:
            break
        j += 1
    body = text[i:j]
    mn = re.search(r"\bmin\s+(" + NUM + ")", body)
    mx = re.search(r"\bmax\s+(" + NUM + ")", body)
    if mn and mx:
        return (float(mn.group(1)) + float(mx.group(1))) / 2
    cps = [float(x) for x in re.findall(r"control_point\s+" + NUM + r"\s+(" + NUM + ")", body)]
    if cps:
        return max(cps)
    v = re.search(r"\b(?:value|fixed|min|max)\s+(" + NUM + ")", body)
    return float(v.group(1)) if v else None


def system_cost(text):
    """{'quota': sum of visual quotas, 'live': estimate, 'area': live x width x height, 'material': [...]}"""
    quota = live = area = 0.0
    mats = []
    for _, a, b in blocks(text, r"^\s*technique\s+(\S+)"):
        t = text[a:b]
        q = value_of(t, "visual_particle_quota")
        q = 500.0 if q is None else q   # the Particle Universe default
        s = 0.0
        for _, ea, eb in blocks(t, r"^\s*emitter\s+(\S+)"):
            e = t[ea:eb]
            r, ttl = value_of(e, "emission_rate"), value_of(e, "time_to_live")
            s += (r if r is not None else 10.0) * (ttl if ttl is not None else 3.0)   # Particle Universe defaults
        lv = min(q, s) if s else min(q, 1.0)
        w, h = value_of(t, "default_particle_width"), value_of(t, "default_particle_height")
        quota += q
        live += lv
        area += lv * (w or 1.0) * (h or 1.0)
        m = re.search(r"^\s*material\s+(\S+)", t, re.M)
        if m:
            mats.append(m.group(1))
    return {"quota": quota, "live": live, "area": area, "material": mats}


def systems(mods):
    """{system name: (mod, path, text)}: the winner per name (later mod, later path); a file may hold several systems."""
    out, defs = {}, {}
    for mod, root in mods:
        for dp, dn, fn in os.walk(root):
            dn.sort()
            for f in sorted(fn):
                if not f.lower().endswith(".pu"):
                    continue
                p = os.path.join(dp, f)
                t = open(p, encoding="utf-8", errors="replace").read()
                for name, a, b in blocks(t, r"^\s*system\s+(\S+)"):
                    out[name] = (mod, p, t[a:b])
                    defs[name] = defs.get(name, 0) + 1
    return out, defs


def scale_text(text, qs, rs, big, bs):
    """Scaled copy of one system block: visual_particle_quota x qs, every emission_rate x rs (number, dyn_random min/max, curve
    control points), default_particle_width/height above `big` x bs."""
    text = re.sub(r"(^\s*visual_particle_quota\s+)(\d+)", lambda m: m.group(1) + str(max(2, int(int(m.group(2)) * qs))), text, flags=re.M)
    for _, a, b in reversed(list(blocks(text, r"^\s*technique\s+(\S+)"))):   # no quota line: the engine default (500) applies
        if not re.search(r"^\s*visual_particle_quota\s", text[a:b], re.M):
            i = text.find("{", a) + 1
            text = text[:i] + "\n        visual_particle_quota                   " + str(max(2, int(500 * qs))) + text[i:]
    out, pos = [], 0
    for _, a, b in blocks(text, r"^\s*emitter\s+(\S+)"):
        if a < pos:
            continue
        out.append(text[pos:a])
        out.append(scale_prop(text[a:b], "emission_rate", rs))
        pos = b
    out.append(text[pos:])
    text = "".join(out)

    def size(m):
        v = float(m.group(2))
        return m.group(1) + fmt(v * bs if v > big else v)
    return re.sub(r"(^\s*default_particle_(?:width|height)\s+)(" + NUM + ")", size, text, flags=re.M)


def fmt(v, as_int=False):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s or "0"


def scale_prop(e, key, k):
    m = re.search(r"^(\s*" + key + r"\s+)(" + NUM + r")\s*$", e, re.M)
    if m:
        return e[:m.start()] + m.group(1) + fmt(float(m.group(2)) * k) + e[m.end():]
    m = re.search(r"^\s*" + key + r"\s+\w+", e, re.M)
    if not m:
        return e
    i = e.find("{", m.end())
    if i < 0:
        return e
    d, j = 0, i
    while j < len(e):
        d += e[j] == "{"
        d -= e[j] == "}"
        if d == 0:
            break
        j += 1
    body = e[i:j + 1]
    body = re.sub(r"(\b(?:min|max|value|fixed)\s+)(" + NUM + ")", lambda m: m.group(1) + fmt(float(m.group(2)) * k), body)
    body = re.sub(r"(control_point\s+" + NUM + r"\s+)(" + NUM + ")", lambda m: m.group(1) + fmt(float(m.group(2)) * k), body)
    return e[:i] + body + e[j + 1:]


def plan(mods, rules):
    P = rules["particles"]
    sysd, defs = systems(mods)
    rows = []
    for name, (mod, path, text) in sorted(sysd.items()):
        c = system_cost(text)
        row = dict(name=name, mod=mod, path=path, defs=defs[name], **c)
        if name in P["systems"]:
            new = scale_text(text, P["quota_scale"], P["rate_scale"], P["big_size"], P["big_size_scale"])
            n = system_cost(new)
            row.update(new_text=new, new_quota=n["quota"], new_live=n["live"], new_area=n["area"])
        rows.append(row)
    return rows


def write(rows, out):
    d = os.path.join(out, "particles", "scripts")
    os.makedirs(d, exist_ok=True)
    keep = set()
    for r in rows:
        if "new_text" in r:
            fn = "KMM_Vram_" + re.sub(r"[^\w.\-]", "_", r["name"]) + ".pu"
            keep.add(fn.lower())
            with open(os.path.join(d, fn), "w", encoding="utf-8", newline="\n") as f:
                f.write(r["new_text"].rstrip() + "\n")
    for f in os.listdir(d):
        if f.lower() not in keep:
            os.remove(os.path.join(d, f))
    return len(keep)


def report(rows, log_info=None):
    ch = [r for r in rows if "new_text" in r]
    L = [f"particles: {len(rows)} systems (winners), {len(ch)} reduced",
         f"  quota {sum(r['quota'] for r in rows):.0f} -> {sum(r.get('new_quota', r['quota']) for r in rows):.0f}",
         f"  live estimate {sum(r['live'] for r in rows):.0f} -> {sum(r.get('new_live', r['live']) for r in rows):.0f}",
         f"  area proxy {sum(r['area'] for r in rows):.0f} -> {sum(r.get('new_area', r['area']) for r in rows):.0f}", ""]
    pm = {}
    for r in rows:
        x = pm.setdefault(r["mod"], [0, 0.0, 0.0])
        x[0] += 1
        x[1] += r["live"]
        x[2] += r.get("new_live", r["live"])
    L.append("by winning mod (systems, live before -> after):")
    for m, x in sorted(pm.items(), key=lambda kv: -kv[1][1])[:12]:
        L.append(f"  {x[0]:4d} {x[1]:8.0f} -> {x[2]:7.0f}  {m}")
    L += ["", "reduced systems (live before -> after, quota before -> after, mod, name):"]
    for r in sorted(ch, key=lambda r: -r["live"]):
        L.append(f"  {r['live']:7.0f} -> {r['new_live']:6.0f}  q {r['quota']:6.0f} -> {r['new_quota']:6.0f}  {r['mod']}  {r['name']}")
    return L


def main():
    from paths import ROOT
    rules = scan.load_rules(ROOT)
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "build", "KMM_Vram")
    mods = scan.enabled_mods(rules["game"], rules["workshop"])
    rows = plan(mods, rules)
    n = write(rows, out)
    print(f"particles: {n} scripts written to {out}")
    print("\n".join(report(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
