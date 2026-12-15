"""Build the "[1 Hour+] Farewell Nod-Krai" compilation video.

Tracks: the Nod Krai playlist page's tracks, in the page's order (ORDER list in
src/pages/playlist/nod-krai.astro, read live so the two never drift apart).
Audio: the same R2 files the site plays (already levelled by publish_track.py),
or local takes with --from-dir.

Steps
  1. fetch/find each track, decode to 48 kHz stereo 16-bit WAV
  2. join the full set twice, 1.5 s of silence between pieces
  3. 2 s fade in at the start, 5 s fade out at the end, AAC 320k
  4. farewell-nod-krai-timestamps.txt from the real decoded lengths
  5. video: farewell-nod-krai-frame.png as a still, 1920x1080, libx264
     stillimage, 2 fps, crf 18, faststart  -> farewell-nod-krai.mp4

The frame picture is NOT generated. If it is missing the script stops after
the audio and timestamps and says so.

Run:  python build_farewell_nod_krai.py [--from-dir DIR] [--frame PNG]
Working files live in ./farewell-nod-krai-work (nothing there is deleted;
downloads already present are reused).
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).parent
TRACKS = ROOT / "src" / "data" / "tracks.json"
PAGE = ROOT / "src" / "pages" / "playlist" / "nod-krai.astro"
WORK = ROOT / "farewell-nod-krai-work"
OUT_VIDEO = ROOT / "farewell-nod-krai.mp4"
OUT_STAMPS = ROOT / "farewell-nod-krai-timestamps.txt"
DEFAULT_FRAME = ROOT / "farewell-nod-krai-frame.png"

CATEGORY = "Nod Krai"
LABEL = "Nod-Krai"
GAP_S = 1.5
FADE_IN_S = 2.0
FADE_OUT_S = 5.0
LOOPS = 2
RATE = 48000


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode:
        sys.exit(f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-1500:]}")
    return r


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def page_order():
    """The ORDER array from the Nod Krai playlist page."""
    src = PAGE.read_text(encoding="utf-8")
    m = re.search(r"const ORDER = \[(.*?)\];", src, re.S)
    if not m:
        sys.exit(f"could not find ORDER in {PAGE}")
    return json.loads("[" + m.group(1).rstrip().rstrip(",") + "]")


def load_tracks():
    data = json.loads(TRACKS.read_text(encoding="utf-8"))
    data = data if isinstance(data, list) else data.get("tracks", data)
    by_title = {t["title"]: t for t in data if t.get("category") == CATEGORY}
    order = page_order()
    missing = [t for t in order if t not in by_title]
    extra = [t for t in by_title if t not in order]
    if missing or extra:
        sys.exit(f"page ORDER and tracks.json disagree. missing: {missing} not in order: {extra}")
    if len(order) != 21:
        sys.exit(f"expected 21 tracks, page has {len(order)}")
    if order[0] != "Nod-Krai" or order[-1] != "Lullaby of the New Moon (I): Somnias a Luna":
        sys.exit("page order does not start with Nod-Krai / end with Lullaby of the New Moon (I)")
    return [by_title[t] for t in order]


def fetch(track, dest_dir):
    name = track["url"].rsplit("/", 1)[-1]
    dest = dest_dir / name
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    req = urllib.request.Request(track["url"], headers={"User-Agent": "farewell-build/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return dest


def find_local(track, folder):
    stems = [Path(track["url"]).stem, slug(track["title"])]
    files = [p for p in folder.iterdir() if p.suffix.lower() in {".wav", ".mp3", ".flac", ".m4a", ".aiff"}]
    for stem in stems:
        for p in files:
            if p.stem.lower() == stem.lower():
                return p
    sys.exit(f"no local take for '{track['title']}' in {folder} (looked for {stems})")


def decode(src, dest):
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime and dest.stat().st_size > 0:
        return
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ar", str(RATE), "-ac", "2",
         "-c:a", "pcm_s16le", str(dest)])


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == RATE and w.getnchannels() == 2 and w.getsampwidth() == 2, path
        return w.getnframes() / RATE


def hms(sec):
    s = int(sec)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def make_silence(path, seconds):
    n = round(seconds * RATE)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"\x00" * (n * 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", type=Path, help="use local takes from this folder instead of the R2 files")
    ap.add_argument("--frame", type=Path, default=DEFAULT_FRAME, help="background picture")
    args = ap.parse_args()

    tracks = load_tracks()
    src_dir, wav_dir = WORK / "source", WORK / "wav"
    src_dir.mkdir(parents=True, exist_ok=True)
    wav_dir.mkdir(exist_ok=True)

    wavs, lengths = [], []
    for i, t in enumerate(tracks, 1):
        src = find_local(t, args.from_dir) if args.from_dir else fetch(t, src_dir)
        wav = wav_dir / f"{i:02d}-{slug(t['title'])}.wav"
        decode(src, wav)
        wavs.append(wav)
        lengths.append(wav_seconds(wav))
        print(f"{i:2d}/21 {t['title']}  {lengths[-1]:.1f}s")

    gap = WORK / "gap.wav"
    make_silence(gap, GAP_S)

    # concat list: full set twice, gap between pieces (none after the very last)
    seq = []
    for _ in range(LOOPS):
        for w in wavs:
            seq.append(w)
            seq.append(gap)
    seq.pop()
    lst = WORK / "concat.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in seq), encoding="utf-8")

    loop_len = sum(lengths) + GAP_S * len(lengths)
    total = loop_len * LOOPS - GAP_S

    # timestamps from the real decoded lengths
    lines, t = [], 0.0
    for title, n in zip((x["title"] for x in tracks), lengths):
        lines.append(f"{title} - {LABEL} {hms(t)}")
        t += n + GAP_S
    lines.append(f"(Loop 2) {LABEL} - {LABEL} {hms(loop_len)}")
    OUT_STAMPS.write_text("\n".join(lines) + "\n", encoding="utf-8")

    audio = WORK / "farewell-nod-krai-audio.m4a"
    fade = f"afade=t=in:st=0:d={FADE_IN_S},afade=t=out:st={total - FADE_OUT_S:.3f}:d={FADE_OUT_S}"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-af", fade, "-c:a", "aac", "-b:a", "320k", str(audio)])
    print(f"audio done: {hms(total)} ({total:.1f}s), timestamps -> {OUT_STAMPS.name}")

    if not args.frame.exists():
        sys.exit(f"STOP: background picture not found: {args.frame}\n"
                 "Audio and timestamps are done. Get farewell-nod-krai-frame.png from Hua, then re-run.")

    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "2", "-i", str(args.frame),
         "-i", str(audio),
         "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
         "-c:v", "libx264", "-tune", "stillimage", "-r", "2", "-crf", "18",
         "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(OUT_VIDEO)])
    probe = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT_VIDEO)])
    print(f"video done: {OUT_VIDEO.name}, {hms(float(probe.stdout))}")


if __name__ == "__main__":
    main()
