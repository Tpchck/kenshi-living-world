"""Offline tests for rollback, failed-install restore and the campaign copy (tools/release.py, T-020).
Everything runs on temporary folders; the game folder and the live saves are never touched."""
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
                 "SNAP": j("releases"), "SAVES": j("saves"), "STATE": j("state"), "SAVE_COPIES": j("save_copies")}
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


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("ALL OK")
