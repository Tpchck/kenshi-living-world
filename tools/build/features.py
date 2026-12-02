"""Рубильники: rules/features.json -> существующие места (Lua-код не меняется).

native.enabled/ws_hook/faction_force/tooltip_compact/ko_hook/drive_log/drive_bias/routine_log/routine_bias/trace_ko/trace_persist/trace_sense/trace_money -> build/KMM_Native/kmm_native.json
links2 (часть дирижёра, не модуль)    -> rules/conductor_params.json params.links2.enabled
runtime_off (список имён модулей)     -> rules/conductor_params.json params.runtime_off {имя: true}: KMM_Gov не вызывает тик этих модулей
   (имена как в KMM_Gov.run/off; пустой список — всё включено; код модулей и их состояние в сейве не трогаются).
   T-002: единственный выключатель модуля. params.traces.enabled / params.self.enabled выводятся из него (модуль не в runtime_off),
   руками их не пишут; ключи traces/self в features.json — противоречие (check).
   (T-002: build/KMM_Conductor/conductor.json, которую читает Lua, — выход сборки: conductor_params + conductor_world, tools/build/conductor_data.py)
slots_ext / dedup_pools               -> rules/streams/wardrobe.json (ключ enabled в секции)
merge                                 -> rules/merge.json enabled

apply() идемпотентна: пишет файл только если значение изменилось, сохраняя формат файла (отступ, переводы строк).
check() -> список противоречий (verify_all): модуль и включён, и выключен; неизвестное имя в runtime_off; место, которое пишет
apply(), правлено руками; в load_order.disabled мод с Lua-рантаймом (disabled — только для модов данных).
python tools\build\features.py          — показать/разложить;  python tools\build\features.py check  — только проверить.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import glob
import json
import os
import re
import sys

ROOT = KMM_ROOT
FEATURES = os.path.join(ROOT, "rules", "features.json")


def _load_exact(path):
    """-> (data, writer) где writer(data) сохраняет в том же формате, что был в файле."""
    raw = open(path, "rb").read().decode("utf-8")
    data = json.loads(raw)
    style = None
    for ind in (None, 1, 2, 4, "\t"):
        for nl in ("\n", "\r\n"):
            for tail in ("", "\n", "\r\n"):
                s = json.dumps(data, ensure_ascii=False, indent=ind)
                if ind is not None:
                    s = s.replace("\n", nl)
                if s + tail == raw:
                    style = (ind, nl, tail)
                    break
            if style:
                break
        if style:
            break
    if style is None:
        style = (1, "\r\n", "")
    ind, nl, tail = style

    def writer(d):
        s = json.dumps(d, ensure_ascii=False, indent=ind)
        if ind is not None:
            s = s.replace("\n", nl)
        open(path, "wb").write((s + tail).encode("utf-8"))
    return data, writer


def load():
    return json.load(open(FEATURES, encoding="utf-8"))


# модули, чей params.<k>.enabled выводится из runtime_off (одно значение — один источник)
DERIVED = ("traces", "self")


def _set(path, setter, write=True):
    """setter(data) -> список изменений (строки); пусто = ничего не писать; write=False — только посчитать."""
    if not os.path.exists(path):
        return []
    data, w = _load_exact(path)
    ch = setter(data)
    if ch and write:
        w(data)
    return [f"{os.path.relpath(path, ROOT)}: {c}" for c in ch]


def _key(d, key, val, label):
    if d.get(key) != val:
        old = d.get(key)
        d[key] = val
        return [f"{label} {old} -> {val}"]
    return []


def apply(write=True):
    """-> список изменённых мест (пусто, если всё уже совпадает); write=False — только посчитать."""
    f = load()
    out = []
    n = f.get("native", {})
    out += _set(os.path.join(ROOT, "build", "KMM_Native", "kmm_native.json"),
                lambda d: sum((_key(d, k, bool(n[k]), k) for k in ("enabled", "ws_hook", "faction_force", "tooltip_compact", "ko_hook", "drive_log", "drive_bias", "routine_log", "routine_bias", "trace_ko", "trace_persist", "trace_sense", "trace_money") if k in n), []), write)
    off = {str(x) for x in f.get("runtime_off") or []}

    def cond(d):
        p = d["params"]
        ch = []
        if "links2" in f and "links2" in p:
            ch += _key(p["links2"], "enabled", bool(f["links2"]), "links2")
        for k in DERIVED:
            if k in p:
                ch += _key(p[k], "enabled", k not in off, k + " (из runtime_off)")
        if "runtime_off" in f:
            want = {str(n): True for n in f["runtime_off"]}
            if p.get("runtime_off") != want:
                ch.append(f"runtime_off {sorted(p.get('runtime_off') or {})} -> {sorted(want)}")
                p["runtime_off"] = want
        return ch
    out += _set(os.path.join(ROOT, "rules", "conductor_params.json"), cond, write)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import conductor_data   # копия, которую читает Lua: params + world (17.11: правки params до игры не доходили)
    if conductor_data.write_build(dry=not write):
        out.append("build\\KMM_Conductor\\conductor.json: <- rules/conductor_params.json + rules/conductor_world.json")
    out += _set(os.path.join(ROOT, "rules", "streams", "wardrobe.json"),
                lambda d: sum((_key(d[k], "enabled", bool(f[k]), k) for k in ("slots_ext", "dedup_pools") if k in f and k in d), []), write)
    if "merge" in f:
        out += _set(os.path.join(ROOT, "rules", "merge.json"), lambda d: _key(d, "enabled", bool(f["merge"]), "merge"), write)
    return out


def modules():
    """Имена модулей рантайма, как их знает KMM_Gov: run("x") / off("x") в Lua сборки."""
    names = set()
    for p in glob.glob(os.path.join(ROOT, "build", "KMM_*", "scripts", "**", "*.lua"), recursive=True):
        names |= set(re.findall(r'\b(?:run|off)\("([a-z_0-9]+)"', open(p, encoding="utf-8", errors="replace").read()))
    return names


def check():
    """-> список противоречий выключателей (пусто — всё согласовано)."""
    f = load()
    bad = []
    known = modules()
    for x in [str(x) for x in f.get("runtime_off") or []]:
        if x not in known:
            bad.append(f"runtime_off: «{x}» не модуль KMM_Gov (известны: {', '.join(sorted(known))})")
    for k in DERIVED:
        if k in f:
            bad.append(f"features.json: ключ «{k}» дублирует runtime_off (модуль выключается только списком runtime_off)")
    for c in apply(write=False):
        if "KMM_Conductor" in c:   # выход сборки: его перепишет kmm_build, руками его не правят
            continue
        bad.append("место не совпадает с features.json (правлено руками или сборка не запускалась; kmm_build перепишет): " + c)
    lo = json.load(open(os.path.join(ROOT, "rules", "load_order.json"), encoding="utf-8"))
    for mod in sorted(lo.get("disabled") or {}):
        if glob.glob(os.path.join(ROOT, "build", mod, "scripts", "**", "*.lua"), recursive=True):
            bad.append(f"load_order.disabled: {mod} несёт Lua-рантайм; модуль выключается runtime_off, disabled — только для модов данных")
    return bad


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if sys.argv[1:2] == ["check"]:
        bad = check()
        print("\n".join("ПРОТИВОРЕЧИЕ: " + b for b in bad) if bad else "features check: OK, выключатели согласованы")
        sys.exit(1 if bad else 0)
    ch = apply()
    print("\n".join("изменено: " + c for c in ch) if ch else "рубильники уже совпадают с rules/features.json")
