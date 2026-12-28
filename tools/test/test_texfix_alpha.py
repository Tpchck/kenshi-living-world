"""Regression test: resizing RGBA gloss/specular textures with A=0 must not destroy RGB channels."""
import os
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "vram"))
import shrink  # noqa: E402


def test_resize_rgba_preserves_rgb_at_zero_alpha():
    im = Image.new("RGBA", (16, 16), (120, 80, 40, 0))
    out = shrink.resize_rgba(im, (8, 8))
    assert out.size == (8, 8) and out.mode == "RGBA"
    r, g, b, a = out.getpixel((4, 4))
    assert r >= 115 and g >= 75 and b >= 35, f"RGB wiped at A=0: {(r, g, b, a)}"
    assert a == 0, f"Alpha drifted: {a}"


def test_write_dds_preserves_rgb_at_zero_alpha():
    im = Image.new("RGBA", (16, 16), (120, 80, 40, 0))
    with tempfile.TemporaryDirectory() as tmp:
        dst = os.path.join(tmp, "test_gloss.dds")
        mips = shrink.write_dds(im, "DXT5", dst)
        assert mips == 5
        reloaded = Image.open(dst).convert("RGBA")
        r, g, b, a = reloaded.getpixel((4, 4))
        assert r >= 110 and g >= 70 and b >= 30, f"DXT5 RGB wiped at A=0: {(r, g, b, a)}"
        assert a == 0, f"DXT5 Alpha drifted: {a}"


if __name__ == "__main__":
    test_resize_rgba_preserves_rgb_at_zero_alpha()
    test_write_dds_preserves_rgb_at_zero_alpha()
    print("test_texfix_alpha: PASS")
