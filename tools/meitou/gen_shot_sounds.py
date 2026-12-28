"""Generate 24 procedural 16-bit PCM mono WAV gunshot sounds for KMM_Meitou (API 11 AddShotSound).

12 distinct acoustic classes x 2 subtle variants (*_01.wav, *_02.wav), 44,100 Hz, peak -1.5 dBFS,
with outdoor desert early reflections and low-pass decaying tails. Validated against Meitou's
WwisePlayer.ReadLoose rules (16-bit PCM WAV, <= 20 s, non-empty).

usage:
  python -I -X utf8 tools/meitou/gen_shot_sounds.py --out build/KMM_Meitou/sounds
"""
from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

SR = 44100


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def _env_exp(n: int, attack_ms: float, tau_ms: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR
    att = np.clip(t / max(attack_ms / 1000.0, 1.0 / SR), 0.0, 1.0)
    return att * np.exp(-t / max(tau_ms / 1000.0, 1.0 / SR))


def _env_band(n: int, start_ms: float, attack_ms: float, hold_ms: float, tau_ms: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR * 1000.0 - start_ms
    out = np.zeros(n, dtype=np.float64)
    m = t >= 0
    tm = t[m]
    att = np.clip(tm / max(attack_ms, 0.05), 0.0, 1.0)
    dec = np.exp(-np.maximum(tm - hold_ms, 0.0) / max(tau_ms, 0.1))
    out[m] = att * dec
    return out


def _fft_filter(x: np.ndarray, lo_hz: float | None = None, hi_hz: float | None = None, slope: float = 2.0) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    spec = np.fft.rfft(x)
    gain = np.ones_like(freqs)
    if lo_hz is not None and lo_hz > 0:
        gain *= 1.0 / np.sqrt(1.0 + (lo_hz / np.maximum(freqs, 1.0)) ** (2.0 * slope))
    if hi_hz is not None and hi_hz > 0:
        gain *= 1.0 / np.sqrt(1.0 + (freqs / hi_hz) ** (2.0 * slope))
    return np.fft.irfft(spec * gain, n=n)


def _sweep_sine(n: int, f0: float, f1: float, tau_ms: float, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR
    f = f1 + (f0 - f1) * np.exp(-t / max(tau_ms / 1000.0, 1e-4))
    return np.sin(2.0 * np.pi * np.cumsum(f) / SR + phase)


def _desert_tail(x: np.ndarray, r: np.random.Generator, wet: float = 0.30, spread: float = 1.0) -> np.ndarray:
    """Outdoor canyon/wasteland early reflections + decaying low-pass air tail."""
    n = len(x)
    out = x.copy()
    taps_ms = [
        (24 * spread, 0.18, 2800),
        (58 * spread, 0.15, 1900),
        (107 * spread, 0.12, 1300),
        (185 * spread, 0.09, 950),
        (295 * spread, 0.06, 700),
    ]
    for delay_ms, gain, lp in taps_ms:
        d = int(delay_ms * SR / 1000.0)
        if d < n:
            delayed = np.zeros(n, dtype=np.float64)
            delayed[d:] = x[: n - d]
            out += _fft_filter(delayed, lo_hz=70, hi_hz=lp, slope=1.5) * gain * wet / 0.30

    # Diffuse outdoor air tail
    tail_noise = _fft_filter(r.standard_normal(n), lo_hz=90, hi_hz=1200, slope=1.5)
    t = np.arange(n, dtype=np.float64) / SR * 1000.0
    tail_env = np.clip((t - 8.0) / 35.0, 0.0, 1.0) * np.exp(-t / (220.0 * spread))
    out += tail_noise * tail_env * (wet * 0.45)
    return out


def _finalize(x: np.ndarray, drive: float = 1.6, fade_out_ms: float = 40.0, target_db: float = -1.5) -> np.ndarray:
    # Remove DC offset
    x = x - np.mean(x)
    peak = np.max(np.abs(x))
    if peak > 1e-9:
        x = x / peak
    # Gentle analog saturation for punch
    x = np.tanh(x * drive) / np.tanh(drive)
    # Smooth end fade to avoid clicks
    fade_n = min(int(fade_out_ms * SR / 1000.0), len(x) // 4)
    if fade_n > 0:
        x[-fade_n:] *= np.linspace(1.0, 0.0, fade_n) ** 1.5
    # Normalize to target dBFS
    peak2 = np.max(np.abs(x))
    amp = 10.0 ** (target_db / 20.0)
    if peak2 > 1e-9:
        x = x * (amp / peak2)
    return np.clip(x * 32767.0, -32768.0, 32767.0).astype(np.int16)


def synth_pistol_bp(var: int) -> np.ndarray:
    r = _rng(101 + var)
    p = 1.0 if var == 0 else 1.055
    n = int(0.62 * SR)
    # Flint/hammer spark click (0-5 ms)
    click = _fft_filter(r.standard_normal(n), lo_hz=2500 * p, hi_hz=9000) * _env_band(n, 0, 0.3, 1.0, 2.5) * 0.35
    # Sharp blackpowder crack
    crack = _fft_filter(r.standard_normal(n), lo_hz=450 * p, hi_hz=5500) * _env_band(n, 3, 0.4, 2.0, 24.0) * 1.15
    # Short dry powder boom
    body = _fft_filter(r.standard_normal(n), lo_hz=80, hi_hz=680 * p) * _env_band(n, 4, 1.2, 6.0, 72.0) * 0.95
    thump = _sweep_sine(n, 165 * p, 52 * p, 35.0) * _env_band(n, 3, 0.8, 3.0, 48.0) * 0.72
    sig = click + crack + body + thump
    return _finalize(_desert_tail(sig, r, wet=0.28, spread=0.85), drive=2.0)


def synth_musket_bp(var: int) -> np.ndarray:
    r = _rng(201 + var)
    p = 1.0 if var == 0 else 0.94
    n = int(0.95 * SR)
    # Pan flash + heavy lock click
    flash = _fft_filter(r.standard_normal(n), lo_hz=1800, hi_hz=8000) * _env_band(n, 0, 0.5, 2.0, 8.0) * 0.32
    # Big blackpowder roar crack
    crack = _fft_filter(r.standard_normal(n), lo_hz=320 * p, hi_hz=4800) * _env_band(n, 5, 0.6, 5.0, 42.0) * 1.25
    # Thick low-mid smoke boom
    boom = _fft_filter(r.standard_normal(n), lo_hz=55, hi_hz=420 * p, slope=2.2) * _env_band(n, 5, 2.0, 15.0, 130.0) * 1.35
    sub = _sweep_sine(n, 125 * p, 38 * p, 70.0) * _env_band(n, 5, 1.5, 6.0, 95.0) * 0.95
    # Slight brass/wood rattle
    rattle = _fft_filter(r.standard_normal(n), lo_hz=1200, hi_hz=3400) * _env_band(n, 12, 2.0, 8.0, 28.0) * 0.16
    sig = flash + crack + boom + sub + rattle
    return _finalize(_desert_tail(sig, r, wet=0.40, spread=1.25), drive=2.2)


def synth_shotgun(var: int) -> np.ndarray:
    r = _rng(301 + var)
    p = 1.0 if var == 0 else 1.04
    n = int(0.88 * SR)
    # Huge initial transient slap
    slap = _fft_filter(r.standard_normal(n), lo_hz=600 * p, hi_hz=7200) * _env_band(n, 0, 0.25, 4.0, 32.0) * 1.35
    # Wide scatter burst
    mid = _fft_filter(r.standard_normal(n), lo_hz=180 * p, hi_hz=1800) * _env_band(n, 1, 0.8, 12.0, 95.0) * 1.25
    # Chest-thumping sub punch
    sub = _sweep_sine(n, 150 * p, 34 * p, 65.0) * _env_band(n, 0, 0.8, 8.0, 90.0) * 1.25
    # Secondary metallic scatter rattle
    metal = _fft_filter(r.standard_normal(n), lo_hz=2600, hi_hz=6500) * _env_band(n, 18, 1.0, 4.0, 20.0) * 0.22
    sig = slap + mid + sub + metal
    return _finalize(_desert_tail(sig, r, wet=0.38, spread=1.15), drive=2.4)


def synth_cannon(var: int) -> np.ndarray:
    r = _rng(401 + var)
    p = 1.0 if var == 0 else 0.92
    n = int(1.35 * SR)
    # Concussive artillery blast
    crack = _fft_filter(r.standard_normal(n), lo_hz=220 * p, hi_hz=4200) * _env_band(n, 0, 0.5, 10.0, 68.0) * 1.30
    boom = _fft_filter(r.standard_normal(n), lo_hz=35, hi_hz=300 * p, slope=2.5) * _env_band(n, 2, 3.0, 40.0, 220.0) * 1.65
    sub = _sweep_sine(n, 95 * p, 24 * p, 140.0) * _env_band(n, 0, 2.0, 25.0, 185.0) * 1.40
    rumble = _fft_filter(r.standard_normal(n), lo_hz=28, hi_hz=150 * p) * _env_band(n, 40, 20.0, 90.0, 320.0) * 0.70
    sig = crack + boom + sub + rumble
    return _finalize(_desert_tail(sig, r, wet=0.50, spread=1.65), drive=2.5, fade_out_ms=90.0)


def synth_revolver(var: int) -> np.ndarray:
    r = _rng(501 + var)
    p = 1.0 if var == 0 else 1.06
    n = int(0.68 * SR)
    # Crisp high-pressure bark
    snap = _fft_filter(r.standard_normal(n), lo_hz=950 * p, hi_hz=9000) * _env_band(n, 0, 0.18, 1.5, 16.0) * 1.35
    bark = _fft_filter(r.standard_normal(n), lo_hz=260 * p, hi_hz=2400) * _env_band(n, 0, 0.5, 3.5, 48.0) * 1.05
    thump = _sweep_sine(n, 210 * p, 58 * p, 28.0) * _env_band(n, 0, 0.4, 2.0, 38.0) * 0.90
    # Metallic cylinder ring
    ring = (
        np.sin(2 * np.pi * 1680 * p * np.arange(n) / SR)
        + 0.5 * np.sin(2 * np.pi * 2410 * p * np.arange(n) / SR)
    ) * _env_band(n, 1, 0.5, 1.0, 26.0) * 0.14
    sig = snap + bark + thump + ring
    return _finalize(_desert_tail(sig, r, wet=0.30, spread=0.95), drive=2.1)


def synth_rifle(var: int) -> np.ndarray:
    r = _rng(601 + var)
    p = 1.0 if var == 0 else 0.96
    n = int(0.58 * SR)
    # Supersonic muzzle whip-crack
    crack = _fft_filter(r.standard_normal(n), lo_hz=1100 * p, hi_hz=10500) * _env_band(n, 0, 0.15, 1.2, 13.0) * 1.40
    # Tight directional punch
    mid = _fft_filter(r.standard_normal(n), lo_hz=240 * p, hi_hz=2200) * _env_band(n, 0, 0.4, 3.0, 36.0) * 1.05
    punch = _sweep_sine(n, 195 * p, 48 * p, 26.0) * _env_band(n, 0, 0.5, 1.5, 36.0) * 0.95
    # Crisp bolt/carrier mechanical clack at ~42 ms
    bolt = _fft_filter(r.standard_normal(n), lo_hz=1900, hi_hz=6800) * _env_band(n, 42, 0.4, 2.0, 9.0) * 0.28
    sig = crack + mid + punch + bolt
    return _finalize(_desert_tail(sig, r, wet=0.28, spread=0.90), drive=2.0)


def synth_suppressed(var: int) -> np.ndarray:
    r = _rng(701 + var)
    p = 1.0 if var == 0 else 1.05
    n = int(0.42 * SR)
    # Pneumatic air hiss + damped thwack
    hiss = _fft_filter(r.standard_normal(n), lo_hz=1200 * p, hi_hz=6200) * _env_band(n, 0, 0.6, 5.0, 32.0) * 0.65
    thwack = _sweep_sine(n, 175 * p, 55 * p, 22.0) * _env_band(n, 0, 0.5, 2.0, 26.0) * 1.15
    puff = _fft_filter(r.standard_normal(n), lo_hz=160, hi_hz=900) * _env_band(n, 0, 1.0, 3.0, 28.0) * 0.72
    bolt = _fft_filter(r.standard_normal(n), lo_hz=2200, hi_hz=7200) * _env_band(n, 36, 0.4, 1.5, 7.0) * 0.30
    sig = hiss + thwack + puff + bolt
    return _finalize(_desert_tail(sig, r, wet=0.10, spread=0.5), drive=1.5)


def synth_bolter(var: int) -> np.ndarray:
    r = _rng(801 + var)
    p = 1.0 if var == 0 else 0.95
    n = int(0.82 * SR)
    # Stage 1: Heavy launcher charge thud + mechanical crunch
    crack = _fft_filter(r.standard_normal(n), lo_hz=700 * p, hi_hz=7500) * _env_band(n, 0, 0.25, 4.0, 24.0) * 1.25
    thud = _sweep_sine(n, 160 * p, 32 * p, 55.0) * _env_band(n, 0, 0.6, 8.0, 72.0) * 1.45
    mid = _fft_filter(r.standard_normal(n), lo_hz=120 * p, hi_hz=1400) * _env_band(n, 0, 0.8, 12.0, 68.0) * 1.30
    # Stage 2: Rocket propellant ignition roar (starts at 18 ms)
    rocket = _fft_filter(r.standard_normal(n), lo_hz=350, hi_hz=3200) * _env_band(n, 18, 8.0, 30.0, 78.0) * 0.68
    # Heavy metallic bolt slam at 55 ms
    slam = _fft_filter(r.standard_normal(n), lo_hz=1500, hi_hz=5200) * _env_band(n, 55, 0.5, 3.0, 14.0) * 0.34
    sig = crack + thud + mid + rocket + slam
    return _finalize(_desert_tail(sig, r, wet=0.38, spread=1.18), drive=2.6)


def synth_lasgun(var: int) -> np.ndarray:
    r = _rng(901 + var)
    p = 1.0 if var == 0 else 1.07
    n = int(0.50 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Iconic snappy high-energy whip-crack sweep
    zap = _sweep_sine(n, 2900 * p, 240 * p, 28.0) * _env_band(n, 0, 0.2, 2.0, 42.0) * 1.05
    # Harmonic edge for laser crispness (softly squared)
    zap2 = np.tanh(_sweep_sine(n, 1450 * p, 120 * p, 32.0) * 2.4) * _env_band(n, 0, 0.2, 2.0, 36.0) * 0.52
    # Ozone air snap
    ozone = _fft_filter(r.standard_normal(n), lo_hz=2200 * p, hi_hz=12000) * _env_band(n, 0, 0.15, 2.0, 22.0) * 0.85
    # Subtle capacitor punch
    punch = _sweep_sine(n, 180 * p, 60 * p, 20.0) * _env_band(n, 0, 0.4, 2.0, 22.0) * 0.55
    sig = zap + zap2 + ozone + punch
    return _finalize(_desert_tail(sig, r, wet=0.22, spread=0.75), drive=1.9)


def synth_plasma(var: int) -> np.ndarray:
    r = _rng(1001 + var)
    p = 1.0 if var == 0 else 0.94
    n = int(0.76 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Searing plasma discharge FM sweep
    mod = np.sin(2 * np.pi * 85 * p * t) * 180.0 * _env_exp(n, 1.0, 120.0)
    f = (920 * p - 780 * p * (1.0 - np.exp(-t / 0.09))) + mod
    core = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * 2.2) * _env_band(n, 0, 0.8, 12.0, 110.0) * 0.95
    # Superheated hiss/whoosh
    sizzle = _fft_filter(r.standard_normal(n), lo_hz=1400, hi_hz=9500) * _env_band(n, 0, 1.0, 14.0, 88.0) * 0.85
    # Deep EM chamber boom
    boom = _sweep_sine(n, 155 * p, 36 * p, 78.0) * _env_band(n, 0, 1.0, 8.0, 96.0) * 1.15
    sig = core + sizzle + boom
    return _finalize(_desert_tail(sig, r, wet=0.30, spread=1.0), drive=2.2)


def synth_gauss(var: int) -> np.ndarray:
    r = _rng(1101 + var)
    p = 1.0 if var == 0 else 1.05
    n = int(0.68 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Hyper-velocity electromagnetic rail snap + harmonic ring
    rail = _sweep_sine(n, 4200 * p, 140 * p, 16.0) * _env_band(n, 0, 0.1, 1.0, 32.0) * 0.95
    crack = _fft_filter(r.standard_normal(n), lo_hz=1600 * p, hi_hz=13000) * _env_band(n, 0, 0.1, 2.0, 18.0) * 1.20
    # Coil discharge buzz/hum decay
    buzz = (
        np.sin(2 * np.pi * 120 * p * t)
        + 0.6 * np.sin(2 * np.pi * 360 * p * t)
        + 0.35 * np.sin(2 * np.pi * 840 * p * t)
    ) * _env_band(n, 0, 0.5, 4.0, 105.0) * 0.36
    # Sharp shockwave thump
    thump = _sweep_sine(n, 230 * p, 42 * p, 34.0) * _env_band(n, 0, 0.3, 2.0, 44.0) * 1.05
    sig = rail + crack + buzz + thump
    return _finalize(_desert_tail(sig, r, wet=0.28, spread=0.95), drive=2.1)


def synth_flamer(var: int) -> np.ndarray:
    r = _rng(1201 + var)
    p = 1.0 if var == 0 else 1.04
    n = int(0.92 * SR)
    # Pilot ignition pop
    pop = _fft_filter(r.standard_normal(n), lo_hz=200, hi_hz=1800) * _env_band(n, 0, 2.0, 6.0, 30.0) * 0.65
    # Roaring pressurized fuel jet
    jet_lo = _fft_filter(r.standard_normal(n), lo_hz=90, hi_hz=620 * p, slope=1.8) * _env_band(n, 4, 28.0, 220.0, 240.0) * 1.20
    jet_hi = _fft_filter(r.standard_normal(n), lo_hz=700 * p, hi_hz=3800, slope=1.5) * _env_band(n, 8, 35.0, 190.0, 210.0) * 0.85
    # Sub rumble of combustion
    rumble = _fft_filter(r.standard_normal(n), lo_hz=45, hi_hz=180) * _env_band(n, 6, 30.0, 240.0, 260.0) * 0.72
    sig = pop + jet_lo + jet_hi + rumble
    return _finalize(sig, drive=1.7, fade_out_ms=100.0)


CLASSES = {
    "pistol_bp": synth_pistol_bp,
    "musket_bp": synth_musket_bp,
    "shotgun": synth_shotgun,
    "cannon": synth_cannon,
    "revolver": synth_revolver,
    "rifle": synth_rifle,
    "suppressed": synth_suppressed,
    "bolter": synth_bolter,
    "lasgun": synth_lasgun,
    "plasma": synth_plasma,
    "gauss": synth_gauss,
    "flamer": synth_flamer,
}


def write_wav(path: Path, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(samples.tobytes())


def verify_wav(path: Path) -> None:
    with wave.open(str(path), "rb") as wf:
        assert wf.getnchannels() == 1, f"{path}: expected mono"
        assert wf.getsampwidth() == 2, f"{path}: expected 16-bit PCM"
        assert wf.getframerate() == SR, f"{path}: expected {SR} Hz"
        n = wf.getnframes()
        dur = n / wf.getframerate()
        assert 0 < dur <= 20.0, f"{path}: invalid duration {dur:.2f}s"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="build/KMM_Meitou/sounds")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    total_bytes = 0
    for cls, fn in CLASSES.items():
        for v in (0, 1):
            p = out_dir / f"{cls}_{v + 1:02d}.wav"
            samples = fn(v)
            write_wav(p, samples)
            verify_wav(p)
            total += 1
            total_bytes += p.stat().st_size
    print(f"gen_shot_sounds: {total} wavs ({total_bytes / 1024:.1f} KB) -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
