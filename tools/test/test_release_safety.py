"""Offline tests for rollback, failed-install restore, the campaign copy and the plugin settings (tools/release.py, T-020).
Everything runs on temporary folders; the game folder and the live saves are never touched."""
import json
import os
import shutil
import sys
import tempfile
from unittest import mock

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import release  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


class World:
    """A fake game folder, snapshot folder and save folder; release.py is pointed at them."""

    def __enter__(self):
        self.dir = tempfile.mkdtemp(prefix="kmm_release_")
        j = lambda *a: os.path.join(self.dir, *a)  # noqa: E731
        names = {"MODS": j("game", "mods"), "CFG": j("game", "data", "mods.cfg"), "REG": j("game", "data", "__mods.list"),
                 "SNAP": j("releases"), "SAVES": j("saves"), "STATE": j("state"), "SAVE_COPIES": j("save_copies"),
                 "INI": j("game", "RE_Kenshi.ini"), "ENGINE_INI_RULES": j("rules", "engine_ini.json")}
        os.makedirs(names["MODS"])
        os.makedirs(os.path.dirname(names["CFG"]))
        self.patches = [mock.patch.object(release, k, v) for k, v in names.items()]
        self.patches.append(mock.patch.object(release, "_game_running", lambda: False))
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.dir, ignore_errors=True)

    def install(self, version):
        for d in release._kmm_dirs():
            shutil.rmtree(os.path.join(release.MODS, d))
        write(os.path.join(release.MODS, "KMM_Fix", "v.txt"), version)
        write(os.path.join(release.MODS, "Foreign", "keep.txt"), "third party")
        write(release.CFG, f"KMM_Fix.mod\r\nbuild-{version}\r\n")

    def version(self):
        return read(os.path.join(release.MODS, "KMM_Fix", "v.txt"))

    def save(self, name, text, when):
        q = os.path.join(release.SAVES, name, "quick.save")
        write(q, text)
        os.utime(q, (when, when))
        write(os.path.join(release.STATE, name + ".kmmstate"), "state " + text)


def snapshot_as(tag):
    """snapshot() with a readable order: the names sort by their tag."""
    with mock.patch.object(release.time, "strftime", lambda fmt: tag):
        return release.snapshot("pre_install")


def expect_exit(fn):
    try:
        fn()
    except SystemExit as e:
        return str(e)
    raise AssertionError("expected a refusal")


def test_rollback_to_the_oldest_snapshot_keeps_its_source():
    with World() as w:
        names = []
        for i in range(8):
            w.install(f"v{i}")
            names.append(snapshot_as(f"20260101_0000{i:02d}"))
        w.install("broken")
        release.rollback(names[0])
        assert w.version() == "v0", w.version()
        assert not release.source_errors(names[0]), "the source snapshot is gone"
        assert all(os.path.isdir(os.path.join(release.SNAP, n)) for n in names), "a snapshot was deleted"
        assert read(os.path.join(release.MODS, "Foreign", "keep.txt")) == "third party"


def test_two_rollbacks_in_a_row_give_the_same_state():
    with World() as w:
        w.install("good")
        snapshot_as("20260101_000001")
        w.install("broken")
        release.rollback()
        assert w.version() == "good"
        release.rollback()
        assert w.version() == "good", "the second rollback brought the broken build back"
        assert "build-good" in read(release.CFG)


def test_bad_source_is_refused_before_anything_is_removed():
    with World() as w:
        w.install("current")
        os.makedirs(os.path.join(release.SNAP, "20260101_000001_pre_install", "mods"))   # empty snapshot
        msg = expect_exit(lambda: release.rollback("20260101_000001_pre_install"))
        assert "не годится" in msg, msg
        assert w.version() == "current"
        expect_exit(lambda: release.rollback("no_such_snapshot"))
        expect_exit(lambda: release.rollback())   # nothing valid to pick by default
        assert w.version() == "current"


def test_first_install_snapshot_can_restore_but_is_not_the_default():
    with World() as w:
        write(release.CFG, "base.mod\r\n")
        snapshot_as("20260101_000001")   # nothing of ours installed yet
        name = "20260101_000001_pre_install"
        assert not release.source_errors(name)
        assert release.default_snapshot() is None
        w.install("first")
        release.replace_with_restore(name, lambda: None)   # no error: nothing to restore
        try:
            release.replace_with_restore(name, lambda: (_ for _ in ()).throw(OSError("x")))
        except OSError:
            pass
        assert release._kmm_dirs() == [], "a failed first install must leave no KMM folders"


def test_test_saves_are_not_the_campaign():
    with World() as w:
        w.save("Ordo Hermeticum", "real", 1_000_000)
        w.save("24days_KMMTEST", "test", 2_000_000)
        w.save("KMM_Test2", "test2", 3_000_000)
        assert release.latest_campaign() == "Ordo Hermeticum"
        write(os.path.join(release.STATE, "Ordo Hermeticum.rumors"), "r")
        dst = release.backup_save("pre_install")
        assert os.path.isfile(os.path.join(dst, "state", "Ordo Hermeticum.rumors"))


def test_unfinished_snapshot_is_never_picked():
    with World() as w:
        w.install("good")
        snapshot_as("20260101_000001")
        write(os.path.join(release.SNAP, "20260101_000002_pre_install" + release.PART, "mods", "KMM_Fix", "v.txt"), "half")
        assert release.default_snapshot() == "20260101_000001_pre_install"


def test_failed_install_restores_the_snapshot():
    for error in (OSError("disk"), SystemExit("mods.cfg refused")):
        with World() as w:
            w.install("good")
            before = snapshot_as("20260101_000001")

            def half_install():
                w.install("half")
                raise error

            try:
                release.replace_with_restore(before, half_install)
            except BaseException as got:   # noqa: BLE001 - the original error must come through
                assert got is error
            else:
                raise AssertionError("the error was swallowed")
            assert w.version() == "good", w.version()
            assert "build-good" in read(release.CFG)


def test_running_game_stops_rollback_and_safe_mode():
    with World() as w:
        w.install("current")
        snapshot_as("20260101_000001")
        with mock.patch.object(release, "_game_running", lambda: True):
            expect_exit(release.rollback)
            expect_exit(release.safe)
        assert w.version() == "current"


def test_campaign_copy_takes_the_newest_save_and_keeps_three():
    with World() as w:
        w.save("old", "a", 1_000_000)
        w.save("played", "b", 2_000_000)
        first = release.backup_save("pre_install")
        assert read(os.path.join(first, "save", "played", "quick.save")) == "b"
        assert read(os.path.join(first, "state", "played.kmmstate")) == "state b"
        assert release.backup_save("before_rollback") == first, "the same save was copied twice"
        for i in range(4):
            w.save("played", "b" + "x" * (i + 1), 3_000_000 + i)
            with mock.patch.object(release.time, "strftime", lambda fmt, i=i: f"29990101_00000{i}"):
                release.backup_save("pre_install")
        kept = release._copies()
        assert len(kept) == release.SAVE_KEEP, kept
        assert read(os.path.join(release.SAVE_COPIES, kept[-1], "save", "played", "quick.save")) == "bxxxx"


def test_no_saves_is_not_an_error():
    with World():
        assert release.backup_save("pre_install") is None


def _vault_stamps(n, w, start=0):
    for i in range(n):
        w.save("played", "v" + "x" * (start + i), 5_000_000 + start + i)
        with mock.patch.object(release.time, "strftime", lambda fmt, i=i: f"2999020{start + i}_000000"):
            release.backup_save(release.SESSION_TAG)


def test_vault_keeps_five_sessions_and_never_deletes_pre_install():
    with World() as w:
        w.save("played", "p", 1_000_000)
        pre = [release.backup_save(t) for t in ("pre_install",)]
        for i in range(3):
            w.save("played", "p" + "y" * (i + 1), 2_000_000 + i)
            with mock.patch.object(release.time, "strftime", lambda fmt, i=i: f"2998010{i}_000000"):
                pre.append(release.backup_save("pre_install"))
        _vault_stamps(7, w)
        tags = [release._copy_tag(c) for c in release._copies()]
        assert tags.count("session") == release.SESSION_KEEP, tags
        assert tags.count("pre_install") == release.SAVE_KEEP, tags
        assert all(os.path.isdir(p) for p in pre[1:]), "vault removed a pre_install copy"
        last = [c for c in release._copies() if release._copy_tag(c) == "session"][-1]
        assert read(os.path.join(release.SAVE_COPIES, last, "save", "played", "quick.save")) == "v" + "x" * 6


def test_vault_does_not_copy_the_same_save_twice_and_reports_errors():
    with World() as w:
        w.save("played", "a", 1_000_000)
        first = release.vault()
        assert release.vault() == first and len(release._copies()) == 1
        w.save("played", "bb", 2_000_000)
        with mock.patch.object(release.shutil, "copytree", side_effect=PermissionError("locked")), \
                mock.patch.object(release, "VAULT_PAUSE", 0):
            assert release.vault() is None, "a failed copy must not raise"
        assert len(release._copies()) == 1 and not [d for d in os.listdir(release.SAVE_COPIES) if d.endswith(release.PART)]


def test_vault_drops_a_copy_torn_by_a_save_in_progress():
    with World() as w:
        w.save("played", "a", 1_000_000)
        real = release.shutil.copytree

        def torn(src, dst, *a, **k):
            real(src, dst, *a, **k)
            w.save("played", "changed", 3_000_000)   # the game saved while the copy ran
        with mock.patch.object(release.shutil, "copytree", torn):
            try:
                release.backup_save("session")
            except OSError:
                pass
            else:
                raise AssertionError("a torn copy was kept")
        assert release._copies() == []


def test_vault_without_saves():
    with World():
        assert release.vault() is None


PLUGIN_INI = ('{\r\n    "CheckUpdates": true,\r\n    "AttackSlots": 5,\r\n    "AttackSlotsOverride": true,\r\n    "MaxSquads": -1,\r\n'
              '    "GameSpeeds": [\r\n        1.0,\r\n        3.0\r\n    ]\r\n}')


def ini_rules(values=None, enabled=True):
    write(release.ENGINE_INI_RULES, json.dumps({"_doc": "x", "enabled": enabled,
          "RE_Kenshi.ini": values or {"AttackSlots": 1, "AttackSlotsOverride": True}}))


def test_engine_ini_changes_only_the_named_values():
    with World():
        write(release.INI, PLUGIN_INI)
        ini_rules()
        wanted = PLUGIN_INI.replace('"AttackSlots": 5', '"AttackSlots": 1')
        assert release.apply_engine_ini() == ["AttackSlots: 5 -> 1"]
        assert read(release.INI) == wanted, read(release.INI)
        stamp = os.stat(release.INI).st_mtime_ns
        assert release.apply_engine_ini() == [] and os.stat(release.INI).st_mtime_ns == stamp
        write(release.INI, PLUGIN_INI.replace('"AttackSlotsOverride": true', '"AttackSlotsOverride": false'))
        assert len(release.apply_engine_ini()) == 2
        assert read(release.INI) == wanted
        assert not os.path.exists(release.INI + ".kmm_tmp")


def test_engine_ini_refusals_leave_the_file_alone():
    with World():
        write(release.INI, PLUGIN_INI)
        assert release.apply_engine_ini() == []          # no rules file
        ini_rules(enabled=False)
        assert release.apply_engine_ini() == []
        ini_rules({"NoSuchKey": 1})
        expect_exit(release.apply_engine_ini)
        ini_rules()
        with mock.patch.object(release, "_game_running", lambda: True):
            expect_exit(release.apply_engine_ini)
        with mock.patch.object(release.os, "replace", side_effect=PermissionError("locked")):
            try:
                release.apply_engine_ini()
            except PermissionError:
                pass
            else:
                raise AssertionError("the write error was swallowed")
        assert read(release.INI) == PLUGIN_INI and not os.path.exists(release.INI + ".kmm_tmp")
        write(release.INI, "not json")
        expect_exit(release.apply_engine_ini)
        assert read(release.INI) == "not json"
        os.remove(release.INI)
        expect_exit(release.engine_ini_plan)
        assert not os.path.exists(release.INI)


def test_rollback_and_failed_install_bring_the_ini_back():
    with World() as w:
        w.install("good")
        write(release.INI, PLUGIN_INI)
        ini_rules()
        before = snapshot_as("20260101_000001")

        def failing():
            release.apply_engine_ini()
            assert read(release.INI) != PLUGIN_INI
            raise OSError("mods.cfg")

        try:
            release.replace_with_restore(before, failing)
        except OSError:
            pass
        assert read(release.INI) == PLUGIN_INI
        release.apply_engine_ini()
        release.rollback(before)
        assert read(release.INI) == PLUGIN_INI


def test_old_snapshot_without_the_ini_leaves_it_alone():
    with World() as w:
        w.install("good")
        before = snapshot_as("20260101_000001")   # no RE_Kenshi.ini yet
        name = before
        assert not os.path.exists(os.path.join(release.SNAP, name, "RE_Kenshi.ini"))
        write(release.INI, PLUGIN_INI)
        w.install("new")
        release.rollback(name)
        assert w.version() == "good" and read(release.INI) == PLUGIN_INI


def test_the_tracked_ini_rule_fits_the_plugin_file():
    with World():
        write(release.INI, PLUGIN_INI)
        write(release.ENGINE_INI_RULES, read(os.path.join(ROOT, "rules", "engine_ini.json")))
        data, changes = release.engine_ini_plan()
        got = json.loads(data.decode("utf-8"))
        assert got["AttackSlots"] == 1 and got["AttackSlotsOverride"] is True and changes == ["AttackSlots: 5 -> 1"]


def _import_report():
    import session_report
    return session_report


def test_foreign_mods_check_uses_cache_and_reports_changes():
    S = _import_report()
    d = tempfile.mkdtemp(prefix="kmm_mods_")
    try:
        import hashlib
        files = {}
        for n in ("a.mod", "b.mod"):
            p = os.path.join(d, n)
            write(p, "data " + n)
            files[n] = (p, hashlib.md5(open(p, "rb").read()).hexdigest())
        src = [(n, p, m) for n, (p, m) in files.items()] + [("gone.mod", os.path.join(d, "gone.mod"), "0" * 32)]
        stat = os.path.join(d, "stat.json")
        line = S.foreign_mods_changed(src, stat)
        assert "без изменений (сверено 2)" in line and "источник недоступен: 1 (gone.mod)" in line, line
        with mock.patch.object(S, "_md5", side_effect=AssertionError("md5 read although size and mtime are unchanged")):
            assert "без изменений" in S.foreign_mods_changed(src, stat)
        write(files["b.mod"][0], "other content!")
        line = S.foreign_mods_changed(src, stat)
        assert "изменились с установки: 1 (b.mod)" in line, line
        assert read(files["a.mod"][0]) == "data a.mod", "a foreign file must not be touched"
        assert "сверка невозможна" in S.foreign_mods_changed([], stat)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_mod_sources_reads_both_manifests():
    S = _import_report()
    d = tempfile.mkdtemp(prefix="kmm_man_")
    try:
        write(os.path.join(d, "i.json"), json.dumps({"mods": {"x.mod": {"md5": "1", "src": "workshop:77"}, "y.mod": {"md5": "2", "src": "build"}}}))
        write(os.path.join(d, "m.json"), json.dumps({"sources": [{"name": "z.mod", "path": "P/z.mod", "md5": "3"},
                                                                  {"name": "x.mod", "path": os.path.join("W", "77", "x.mod"), "md5": "1"}]}))
        got = S.mod_sources(os.path.join(d, "i.json"), os.path.join(d, "m.json"), "W")
        assert [g[0] for g in got] == ["x.mod", "z.mod"], got
        assert S.mod_sources(os.path.join(d, "no.json"), os.path.join(d, "no2.json")) == []
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_health_trend_row_and_growth():
    S = _import_report()
    import datetime
    d = tempfile.mkdtemp(prefix="kmm_health_")
    try:
        sv = os.path.join(d, "saves")
        write(os.path.join(sv, "camp", "quick.save"), "12345")
        write(os.path.join(sv, "camp", "zone", "tile1.hkt"), "z")
        write(os.path.join(sv, "camp", "zone", "tile2.hkt"), "zz")
        write(os.path.join(sv, "KMM_Test", "quick.save"), "ignored")
        dbg = os.path.join(d, "debug.log")
        write(dbg, "t [KMM_Conductor] state saved 1 parts tag=a name=q bytes=100 files=[x]\nt [KMM_Conductor] state saved 2 parts tag=b name=q bytes=250 files=[x]\n")
        tr = os.path.join(d, "trend.tsv")
        row = S.trend_row(sv, dbg, datetime.datetime(2026, 11, 27, 12, 0))
        assert row["campaign"] == "camp" and row["zone_files"] == 2 and row["state_bytes"] == 250 and row["save_bytes"] == 5 + 1 + 2, row
        assert S.trend_update(row, tr) is None
        write(os.path.join(sv, "camp", "zone", "tile3.hkt"), "zzz")
        row2 = S.trend_row(sv, dbg, datetime.datetime(2026, 11, 27, 13, 0))
        prev = S.trend_update(row2, tr, write=False)
        assert prev["zone_files"] == 2 and row2["zone_files"] == 3, prev
        assert len(read(tr).splitlines()) == 2, "write=False must not add a row"
        lines = S.health_section(["журнал Windows (драйвер, крэши kenshi), 3 событий:"], write=False, dumps_dir=d, save_root=sv, trend_path=tr)
        assert len(lines) == 2 and "crashDump 0" in lines[0] and "журнале Windows за сессию: 3" in lines[0] and "зоны +1" in lines[1], lines
        assert S.health_section([], write=False, dumps_dir=d, save_root=os.path.join(d, "none"), trend_path=tr)[1].startswith("сейв кампании: не найден")
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("ALL OK")
