"""Raise a quiet piano track to -16 LUFS with a gentle, oversampled look-ahead limiter.
python limit_sample.py <in> <out.mp3> [--target -16]  (prints gain and how much audio the limiter touches)"""
import sys, re, subprocess, numpy as np
src, dst = sys.argv[1], sys.argv[2]; target = float(sys.argv[3]) if len(sys.argv) > 3 else -16.0
CEIL_DB = -1.2
def measure(p, af=None):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", p] + (["-af", af + ",ebur128=peak=true"] if af else ["-af", "ebur128=peak=true"]) + ["-f", "null", "-"]
    s = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace").stderr; s = s[s.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s)[1]), float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)[1])
i0, tp0 = measure(src)
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True).stdout
pk = np.abs(np.frombuffer(raw, np.float32).reshape(-1, 2)).max(1)
ceil = 10 ** (CEIL_DB / 20)
for gain0 in [target - i0]:
    pass
def run(gain):
    af = (f"aresample=176400,volume={gain:.2f}dB,"
          f"alimiter=limit={ceil:.4f}:attack=5:release=120:level=false:asc=1:asc_level=0.5,aresample=44100")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", af, "-c:a", "libmp3lame", "-b:a", "320k", dst], check=True)
    return measure(dst)
gain = target - i0
for _ in range(3):  # limiter lowers loudness a touch; nudge until within 0.2 LU
    i1, tp1 = run(gain)
    if abs(i1 - target) < 0.2: break
    gain += target - i1
over_ms = (pk * 10 ** (gain / 20) > ceil).sum() / 44.1
print(f"{src.split('/')[-1]}: {i0:.1f} -> {i1:.1f} LUFS, +{gain:.1f} dB, true peak {tp0:.1f} -> {tp1:.1f}, limiter works on {over_ms:.0f} ms of {len(pk)/44100:.0f} s")
