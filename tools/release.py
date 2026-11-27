"""Снимки установленной сборки и откат одной командой.

python tools\\release.py snapshot          — снимок: Kenshi\\mods\\KMM_* + data\\mods.cfg + data\\__mods.list + RE_Kenshi.ini
python tools\\release.py rollback          — вернуть состояние до последней установки (последний снимок *_pre_install);
                                            повторный запуск даёт то же самое состояние
python tools\\release.py rollback <имя>    — вернуть конкретный снимок
python tools\\release.py safe              — аварийный режим: mods.cfg без KMM_* (наши моды выключены, основа сборки остаётся)
python tools\\release.py vault             — кладовая: копия свежей кампании с тегом session в backup\\saves (5 штук, игра может идти)
python tools\\release.py list              — список снимков

kmm_build.py --install сам делает snapshot перед копированием. Ванильные файлы не трогаются.
Настройки плагина: установка ставит в RE_Kenshi.ini только ключи из rules/engine_ini.json; снимок хранит файл целиком,
восстановление возвращает его (снимок без этого файла текущий RE_Kenshi.ini не трогает).
Снимки сами не удаляются (T-020): откат проверяет источник до того, как что-то тронуть в игре.
Перед установкой, откатом и safe самая свежая кампания и её state/ копируются в backup\\saves\\ (хранятся 3 разные копии):
сейв, записанный одной сборкой, под другой может потерять объекты при следующем сохранении.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import re
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi"
MODS = os.path.join(GAME, "mods")
CFG = os.path.join(GAME, "data", "mods.cfg")
REG = os.path.join(GAME, "data", "__mods.list")
INI = os.path.join(GAME, "RE_Kenshi.ini")                          # настройки плагина (JSON)
ENGINE_INI_RULES = os.path.join(ROOT, "rules", "engine_ini.json")  # какие ключи RE_Kenshi.ini ставит установка
SNAP = os.path.join(ROOT, "backup", "releases")
SAVES = os.path.expandvars(r"%LOCALAPPDATA%\kenshi\save")
STATE = os.path.join(ROOT, "state")
SAVE_COPIES = os.path.join(ROOT, "backup", "saves")
SAVE_KEEP = 3          # копий перед установкой/откатом/safe (любые теги, кроме session)
SESSION_TAG = "session"
SESSION_KEEP = 5       # копий кладовой кампании (python tools/release.py vault), считаются отдельно от SAVE_KEEP
VAULT_TRIES = 3        # сейв открыт игрой на запись (идёт сохранение): повторы с паузой
VAULT_PAUSE = 5.0
SNAP_NOTE = 8          # от стольких снимков печатается напоминание о месте на диске
PART = ".part"         # недописанный снимок или копия сейва: такой папкой не восстанавливают


def _game_running():
    try:
        out = subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()
    except Exception:
        return False
    return "kenshi_x64.exe" in out


def require_game_closed():
    if _game_running():
        sys.exit("Kenshi запущен — закройте игру")


def _kmm_dirs():
    return sorted(d for d in os.listdir(MODS) if d.startswith("KMM_") and os.path.isdir(os.path.join(MODS, d)))


def _free_name(base, stamp):
    """stamp, а если такая папка уже есть (две операции в одну секунду) — stamp_2, stamp_3, ..."""
    name, n = stamp, 1
    while os.path.exists(os.path.join(base, name)) or os.path.exists(os.path.join(base, name + PART)):
        n += 1
        name = f"{stamp}_{n}"
    return name


def _list():
    if not os.path.isdir(SNAP):
        return []
    return sorted(d for d in os.listdir(SNAP) if not d.endswith(PART) and os.path.isdir(os.path.join(SNAP, d)))


def snapshot(tag=""):
    stamp = time.strftime("%Y%m%d_%H%M%S") + (f"_{tag}" if tag else "")
    os.makedirs(SNAP, exist_ok=True)
    stamp = _free_name(SNAP, stamp)
    dst = os.path.join(SNAP, stamp)
    os.makedirs(os.path.join(dst + PART, "mods"))
    for d in _kmm_dirs():
        shutil.copytree(os.path.join(MODS, d), os.path.join(dst + PART, "mods", d))
    for f in (CFG, REG, INI):
        if os.path.exists(f):
            shutil.copy2(f, os.path.join(dst + PART, os.path.basename(f)))
    os.rename(dst + PART, dst)
    print("снимок:", dst)
    n = len(_list())
    if n > SNAP_NOTE:
        print(f"снимков {n} (backup\\releases, каждый около 0,5 ГБ): сами не удаляются, лишние убирают руками")
    return stamp


def source_errors(name):
    """Почему из снимка нельзя восстановиться ([] = можно)."""
    src = os.path.join(SNAP, name)
    if name.endswith(PART) or not os.path.isdir(src):
        return [f"нет снимка {name}"]
    errs = []
    if not os.path.isdir(os.path.join(src, "mods")):
        errs.append("в снимке нет папки mods")   # пустая папка допустима: снимок первой установки не содержит KMM_*
    if not os.path.isfile(os.path.join(src, os.path.basename(CFG))):
        errs.append("в снимке нет mods.cfg")
    return errs


def restore(name):
    """Вернуть моды KMM_*, mods.cfg, реестр лаунчера и RE_Kenshi.ini из снимка. Источник проверяется до первого удаления."""
    errs = source_errors(name)
    if errs:
        sys.exit(f"снимок {name} не годится, игра не тронута: " + "; ".join(errs))
    src = os.path.join(SNAP, name)
    for d in _kmm_dirs():
        shutil.rmtree(os.path.join(MODS, d))
    for d in sorted(os.listdir(os.path.join(src, "mods"))):
        shutil.copytree(os.path.join(src, "mods", d), os.path.join(MODS, d))
    for f in (CFG, REG):
        b = os.path.join(src, os.path.basename(f))
        if os.path.exists(b):
            shutil.copy2(b, f)
    b = os.path.join(src, os.path.basename(INI))
    if os.path.isfile(b):   # старые снимки без этого файла: текущий RE_Kenshi.ini остаётся как есть
        with open(b, "rb") as h:
            _write_atomic(INI, h.read())


def _write_atomic(path, data):
    """Запись через временный файл рядом: path либо прежний, либо записан целиком."""
    tmp = path + ".kmm_tmp"
    try:
        with open(tmp, "wb") as h:
            h.write(data)
            h.flush()
            os.fsync(h.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


_JSON_SCALAR = r'(?:true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|"(?:[^"\\]|\\.)*")'


def engine_ini_plan():
    """Что установка изменит в RE_Kenshi.ini по rules/engine_ini.json: (новые байты | None = менять нечего, строки изменений).
    Меняется только текст значения названных ключей: остальные ключи, отступы и концы строк остаются байт в байт.
    Любая неясность (нет файла или ключа, не JSON) — sys.exit; ничего не пишет."""
    def refuse(why):
        sys.exit(f"RE_Kenshi.ini не изменён: {why}")

    if not os.path.isfile(ENGINE_INI_RULES):
        return None, []
    try:
        with open(ENGINE_INI_RULES, encoding="utf-8") as h:
            rules = json.load(h)
        if not rules.get("enabled"):
            return None, []
        base = os.path.basename(INI)
        files = {k: v for k, v in rules.items() if k != "enabled" and not k.startswith("_")}
        if sorted(files) != [base] or not isinstance(files[base], dict):
            refuse(f"rules/engine_ini.json должен называть только {base}, а называет {sorted(files)}")
        wanted = files[base]
        with open(INI, "rb") as h:
            text = h.read().decode("utf-8")
        old = json.loads(text.lstrip("﻿"))
        new, changes = text, []
        for key, value in wanted.items():
            if not isinstance(value, (bool, int, float, str)):
                refuse(f"значение ключа {key} в правилах не простое")
            if key not in old:
                refuse(f"в файле нет ключа {key}")
            found = list(re.finditer("(" + re.escape(json.dumps(key)) + r"\s*:\s*)(" + _JSON_SCALAR + ")", new))
            if len(found) != 1:
                refuse(f"ключ {key} найден в тексте {len(found)} раз")
            if json.dumps(old[key]) != json.dumps(value):
                m = found[0]
                new = new[:m.start(2)] + json.dumps(value) + new[m.end(2):]
                changes.append(f"{key}: {json.dumps(old[key])} -> {json.dumps(value)}")
        got = json.loads(new.lstrip("﻿"))
        if json.dumps(got, sort_keys=True) != json.dumps(dict(old, **wanted), sort_keys=True):
            refuse("после замены изменилось не только названное")
    except (OSError, ValueError, AttributeError, TypeError) as e:
        refuse(f"{type(e).__name__}: {e}")
    return (new.encode("utf-8") if changes else None), changes


def apply_engine_ini():
    """Привести названные ключи RE_Kenshi.ini к правилам (только при закрытой игре) -> строки изменений."""
    require_game_closed()
    data, changes = engine_ini_plan()
    if data is not None:
        _write_atomic(INI, data)
    print("RE_Kenshi.ini:", "; ".join(changes) if changes else "менять нечего")
    return changes


def replace_with_restore(name, apply):
    """apply() меняет папки модов и mods.cfg; при любой ошибке (и sys.exit) возвращается снимок name, ошибка идёт дальше."""
    try:
        return apply()
    except BaseException:
        if _game_running():
            print(f"УСТАНОВКА СОРВАНА, игра запущена: закройте её и выполните python tools\\release.py rollback {name}")
        else:
            print(f"УСТАНОВКА СОРВАНА: возвращаю снимок {name}")
            try:
                restore(name)
                print("прежняя сборка возвращена")
            except BaseException as e:   # noqa: BLE001 - сообщить и пробросить исходную ошибку
                print(f"ВОЗВРАТ НЕ УДАЛСЯ ({type(e).__name__}: {e}): python tools\\release.py rollback {name}")
        raise


def latest_campaign():
    """Имя папки сейва с самым свежим quick.save | None."""
    best, when = None, -1.0
    if os.path.isdir(SAVES):
        for d in os.listdir(SAVES):
            if "kmm" in d.lower():   # тестовые и смоук-сейвы (KMMTEST, KMM_Test2) не кампания
                continue
            q = os.path.join(SAVES, d, "quick.save")
            if os.path.isfile(q) and os.path.getmtime(q) > when:
                best, when = d, os.path.getmtime(q)
    return best


def _copies():
    if not os.path.isdir(SAVE_COPIES):
        return []
    return sorted(d for d in os.listdir(SAVE_COPIES) if not d.endswith(PART)
                  and os.path.isfile(os.path.join(SAVE_COPIES, d, "copy.json")))


def _copy_tag(name):
    try:
        return json.load(open(os.path.join(SAVE_COPIES, name, "copy.json"), encoding="utf-8")).get("tag", "")
    except (OSError, ValueError):
        return ""


def _trim_copies(tag):
    """Кладовая (session) и копии перед операциями считаются порознь: одни не вытесняют другие."""
    mine = [c for c in _copies() if (_copy_tag(c) == SESSION_TAG) == (tag == SESSION_TAG)]
    for old_copy in mine[:-(SESSION_KEEP if tag == SESSION_TAG else SAVE_KEEP)]:
        shutil.rmtree(os.path.join(SAVE_COPIES, old_copy))


def _mark_of(name):
    st = os.stat(os.path.join(SAVES, name, "quick.save"))
    return {"campaign": name, "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def backup_save(tag):
    """Копия самой свежей кампании и её state/ в backup/saves/ -> путь копии | None (сейвов нет).
    Тот же сейв повторно не копируется (кладовая session сверяется со всеми копиями, остальные — с последней).
    Хранятся SAVE_KEEP копий перед операциями и SESSION_KEEP копий кладовой, отдельно друг от друга.
    Сейв только читается; если quick.save изменился за время копирования (игра сохраняла), копия отбрасывается."""
    name = latest_campaign()
    if name is None:
        print("копия сейва: сейвов нет")
        return None
    mark = _mark_of(name)
    have = _copies()
    for cand in (reversed(have) if tag == SESSION_TAG else have[-1:]):
        last = os.path.join(SAVE_COPIES, cand)
        old = json.load(open(os.path.join(last, "copy.json"), encoding="utf-8"))
        if {k: old.get(k) for k in mark} == mark:
            print(f"копия сейва: «{name}» не менялся, копия {last}")
            return last
    os.makedirs(SAVE_COPIES, exist_ok=True)
    stamp = _free_name(SAVE_COPIES, time.strftime("%Y%m%d_%H%M%S") + f"_{tag}")
    dst = os.path.join(SAVE_COPIES, stamp)
    try:
        shutil.copytree(os.path.join(SAVES, name), os.path.join(dst + PART, "save", name))
        os.makedirs(os.path.join(dst + PART, "state"))
        for f in sorted(os.listdir(STATE)) if os.path.isdir(STATE) else []:
            if f.startswith(name + ".") or f == "last.kmmstate":
                shutil.copy2(os.path.join(STATE, f), os.path.join(dst + PART, "state", f))
        if _mark_of(name) != mark:
            raise OSError("сейв менялся во время копирования (идёт сохранение)")
        json.dump(dict(mark, tag=tag), open(os.path.join(dst + PART, "copy.json"), "w", encoding="utf-8"), ensure_ascii=False)
        os.rename(dst + PART, dst)
    except BaseException:
        shutil.rmtree(dst + PART, ignore_errors=True)
        raise
    _trim_copies(tag)
    print(f"копия сейва «{name}»: {dst}")
    return dst


def vault():
    """Кладовая кампании: копия сейва с тегом session (можно при запущенной игре, сейв только читается).
    -> путь копии | None; ошибка не бросается, а печатается (после повторов, если сейв занят записью)."""
    err = None
    for i in range(VAULT_TRIES):
        try:
            return backup_save(SESSION_TAG)
        except Exception as e:   # noqa: BLE001
            err = e
            if i + 1 < VAULT_TRIES:
                time.sleep(VAULT_PAUSE)
    print(f"ВНИМАНИЕ: кладовая кампании не скопирована ({type(err).__name__}: {err}); повторите позже: python tools\\release.py vault")
    return None


def _try_backup_save(tag):
    """Аварийные операции не останавливаются из-за копии: о неудаче сообщается."""
    try:
        backup_save(tag)
    except Exception as e:   # noqa: BLE001
        print(f"ВНИМАНИЕ: сейв не скопирован ({type(e).__name__}: {e})")


def default_snapshot():
    """Последний годный снимок состояния до установки | None."""
    for name in reversed(_list()):
        if "_pre_install" in name and not source_errors(name) and                 any(d.startswith("KMM_") for d in os.listdir(os.path.join(SNAP, name, "mods"))):
            return name
    return None


def rollback(name=None):
    require_game_closed()
    if name is None:
        name = default_snapshot()
        if name is None:
            sys.exit("нет годного снимка *_pre_install; есть: " + (", ".join(_list()) or "ничего"))
    errs = source_errors(name)
    if errs:
        sys.exit(f"снимок {name} не годится, игра не тронута: " + "; ".join(errs) + f"; есть: {', '.join(_list())}")
    _try_backup_save("before_rollback")
    before = snapshot("before_rollback")   # откат тоже обратим: release.py rollback <этот снимок>
    replace_with_restore(before, lambda: restore(name))
    print("откат на снимок:", name)


def safe():
    require_game_closed()
    _try_backup_save("before_safe")
    snapshot("before_safe")
    raw = open(CFG, "rb").read().decode("utf-8")
    lines = [l for l in raw.split("\r\n") if l]
    keep = [l for l in lines if not l.startswith("KMM_") or l == "KMM_Merged.mod"]   # KMM_Merged — слитые чужие малые моды, не наши правки
    open(CFG, "wb").write("".join(l + "\r\n" for l in keep).encode("utf-8"))
    print(f"аварийный режим: выключено {len(lines) - len(keep)} модов KMM_*, осталось {len(keep)}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    if a[0] == "snapshot":
        snapshot(a[1] if len(a) > 1 else "")
    elif a[0] == "rollback":
        rollback(a[1] if len(a) > 1 else None)
    elif a[0] == "safe":
        safe()
    elif a[0] == "vault":
        vault()
    else:
        print("\n".join(_list()) or "снимков нет")
