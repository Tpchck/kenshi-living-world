"""The Meitou load order (tools/meitou/mods_cfg.py): code mods without an original, and settings laid under the player's own."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("meitou_mods_cfg", ROOT / "tools" / "meitou" / "mods_cfg.py")
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)


def world(tmp_path, monkeypatch, subscribed):
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "meitou.json").write_text(
        '{"drop": {"Gone.mod": "x"}, "ports": {}, "add": {"Extra.mod": "11"}, "settings": {"m": {"Pay": "6"}}}', encoding="utf8")
    kenshi, shop = tmp_path / "Kenshi", tmp_path / "shop"
    (kenshi / "data").mkdir(parents=True)
    (kenshi / "data" / "mods.cfg").write_text("A.mod\nGone.mod\nKMM_Meitou.mod\n", encoding="utf8")
    for n in ("A", "KMM_Meitou"):
        (kenshi / "mods" / n).mkdir(parents=True)
        (kenshi / "mods" / n / f"{n}.mod").write_bytes(b"")
    if subscribed:
        (shop / "11").mkdir(parents=True)
        (shop / "11" / "Extra.mod").write_bytes(b"")
    monkeypatch.setattr(mc, "ROOT", tmp_path)
    monkeypatch.setattr(mc, "KENSHI", kenshi)
    monkeypatch.setattr(mc, "WORKSHOP", shop)


def test_added_code_mod_stands_before_ours(tmp_path, monkeypatch):
    world(tmp_path, monkeypatch, True)
    out, gone, missing, undecided, absent = mc.generate()
    assert out == ["A.mod", "Extra.mod", "KMM_Meitou.mod"]
    assert (missing, undecided, absent) == ([], [], [])


def test_unsubscribed_code_mod_is_reported_not_an_error(tmp_path, monkeypatch):
    world(tmp_path, monkeypatch, False)
    out, _, missing, undecided, absent = mc.generate()
    assert out == ["A.mod", "KMM_Meitou.mod"]
    assert missing == ["Extra.mod"] and not undecided and not absent


def test_the_players_own_setting_wins():
    config = {"modSettings": {"m": {"Pay": "50"}}, "vSync": True}
    assert mc.keep_settings(config, {"m": {"Pay": "6", "Bonus": "1"}, "n": {"X": "2"}}) == ["m.Bonus", "n.X"]
    assert config == {"modSettings": {"m": {"Pay": "50", "Bonus": "1"}, "n": {"X": "2"}}, "vSync": True}
