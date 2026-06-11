#!/usr/bin/env python3
"""vidframes.py - deterministic helpers for the video-to-ppt pipeline.

Uses a pip-bundled ffmpeg (imageio-ffmpeg) so no system ffmpeg is required,
and Pillow for contact sheets / cropping.

Subcommands:
  probe      <video>                         Print duration, resolution, fps, audio + narration loudness.
  survey     <video> <outdir> [--interval N] Extract 1 frame every N sec (default 3) + build contact sheets.
  grab       <video> <outdir> --times t1,t2  Extract full-resolution frames at the given second marks.
  crop       <src> <out> --box L,T,R,B       Crop a frame to a slide-ready region (pixels).
  transcribe <video> [--model base] [--out f] Transcribe narration with faster-whisper (timestamped; .txt/.srt).

All times are in seconds (floats allowed). Run any subcommand with -h for details.
"""
import argparse, glob, math, os, re, subprocess, sys


def ffmpeg():
    try:
        import imageio_ffmpeg
    except ImportError:
        sys.exit("Missing dependency: pip install imageio-ffmpeg")
    return imageio_ffmpeg.get_ffmpeg_exe()


def _pil():
    try:
        from PIL import Image, ImageDraw  # noqa
    except ImportError:
        sys.exit("Missing dependency: pip install Pillow")
    from PIL import Image, ImageDraw
    return Image, ImageDraw


def _run(args):
    return subprocess.run(args, capture_output=True, text=True)


def probe(video):
    ff = ffmpeg()
    info = _run([ff, "-hide_banner", "-i", video]).stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    secs = None
    if dur:
        h, m, s = dur.groups()
        secs = int(h) * 3600 + int(m) * 60 + float(s)
        print(f"Duration: {h}:{m}:{s}  ({secs:.1f}s)")
    for line in info.splitlines():
        if "Stream" in line and ("Video" in line or "Audio" in line):
            print(line.strip())
    has_audio = "Audio:" in info
    if has_audio:
        vol = _run([ff, "-hide_banner", "-i", video, "-af", "volumedetect",
                    "-f", "null", os.devnull]).stderr
        mean = re.search(r"mean_volume: ([\-\d.]+) dB", vol)
        mx = re.search(r"max_volume: ([\-\d.]+) dB", vol)
        if mean and mx:
            m_v = float(mean.group(1))
            print(f"Audio loudness: mean {m_v} dB, max {mx.group(1)} dB")
            print("Likely narration." if m_v > -35 else
                  "Audio is quiet - probably ambient/typing, not narration.")
    else:
        print("No audio track.")
    return secs


def survey(video, outdir, interval=3):
    ff = ffmpeg()
    Image, ImageDraw = _pil()
    frames_dir = os.path.join(outdir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    _run([ff, "-hide_banner", "-loglevel", "error", "-i", video,
          "-vf", f"fps=1/{interval},scale=960:-1",
          os.path.join(frames_dir, "f_%03d.jpg")])
    frames = sorted(glob.glob(os.path.join(frames_dir, "f_*.jpg")))
    if not frames:
        sys.exit("No frames extracted - check the video path.")
    cols, per, thumbw = 4, 12, 460
    sheets = []
    for gi in range(0, len(frames), per):
        chunk = frames[gi:gi + per]
        rows = math.ceil(len(chunk) / cols)
        ims = [Image.open(f) for f in chunk]
        w, h = ims[0].size
        tw = thumbw; th = int(h * thumbw / w); pad = 28
        sheet = Image.new("RGB", (cols * tw, rows * (th + pad)), "white")
        d = ImageDraw.Draw(sheet)
        for i, im in enumerate(ims):
            r, c = divmod(i, cols)
            sheet.paste(im.resize((tw, th)), (c * tw, r * (th + pad) + pad))
            idx = gi + i + 1
            d.text((c * tw + 4, r * (th + pad) + 6),
                   f"#{idx}  t={(idx - 1) * interval}s", fill="red")
        out = os.path.join(outdir, f"sheet_{gi // per + 1}.jpg")
        sheet.save(out, quality=80); sheets.append(out)
    print(f"{len(frames)} frames at {interval}s spacing.")
    print("Contact sheets (view these to map the workflow):")
    for s in sheets:
        print("  " + s)


def grab(video, outdir, times):
    ff = ffmpeg()
    os.makedirs(outdir, exist_ok=True)
    for t in times:
        out = os.path.join(outdir, f"t_{str(t).replace('.', '_')}s.jpg")
        _run([ff, "-hide_banner", "-loglevel", "error", "-ss", str(t),
              "-i", video, "-frames:v", "1", "-q:v", "2", out])
        print("  " + out)


def crop(src, out, box):
    Image, _ = _pil()
    im = Image.open(src).crop(box)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out, quality=92)
    print(f"{out}  {im.size}")


def _srt_ts(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def transcribe(video, model_size="base", out=None, device="cpu", compute_type="int8"):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Missing dependency: pip install faster-whisper")
    print(f"Loading '{model_size}' model (first run downloads from Hugging Face)...", flush=True)
    try:
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
    except Exception as e:
        sys.exit(f"Could not load model (network/HF access may be blocked): {e!r}")
    print("Transcribing...", flush=True)
    segments, info = model.transcribe(video, vad_filter=True)
    print(f"Language: {info.language} (p={info.language_probability:.2f})")
    txt_lines, srt_blocks, n = [], [], 0
    for i, s in enumerate(segments, 1):
        t = s.text.strip()
        print(f"[{s.start:7.1f}-{s.end:7.1f}] {t}")
        txt_lines.append(f"[{s.start:.1f}-{s.end:.1f}] {t}")
        srt_blocks.append(f"{i}\n{_srt_ts(s.start)} --> {_srt_ts(s.end)}\n{t}\n")
        n = i
    if n == 0:
        print("(no speech detected)")
    if out:
        base = os.path.splitext(out)[0]
        d = os.path.dirname(os.path.abspath(base))
        if d:
            os.makedirs(d, exist_ok=True)
        with open(base + ".txt", "w", encoding="utf-8") as f:
            f.write("\n".join(txt_lines) + "\n")
        with open(base + ".srt", "w", encoding="utf-8") as f:
            f.write("\n".join(srt_blocks) + "\n")
        print(f"Wrote {base}.txt and {base}.srt")
    print(f"--- {n} segments ---")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("probe"); a.add_argument("video")
    a = sub.add_parser("survey"); a.add_argument("video"); a.add_argument("outdir")
    a.add_argument("--interval", type=float, default=3)
    a = sub.add_parser("grab"); a.add_argument("video"); a.add_argument("outdir")
    a.add_argument("--times", required=True, help="comma-separated seconds, e.g. 8,30,54")
    a = sub.add_parser("crop"); a.add_argument("src"); a.add_argument("out")
    a.add_argument("--box", required=True, help="L,T,R,B in pixels")
    a = sub.add_parser("transcribe"); a.add_argument("video")
    a.add_argument("--model", default="base",
                   help="tiny|base|small|medium|large-v3 (default base)")
    a.add_argument("--out", default=None, help="output path prefix; writes .txt and .srt")
    a.add_argument("--device", default="cpu")
    a.add_argument("--compute-type", dest="compute_type", default="int8")

    n = p.parse_args()
    if n.cmd == "probe":
        probe(n.video)
    elif n.cmd == "survey":
        survey(n.video, n.outdir, n.interval)
    elif n.cmd == "grab":
        grab(n.video, n.outdir, [float(x) for x in n.times.split(",")])
    elif n.cmd == "crop":
        crop(n.src, n.out, tuple(int(x) for x in n.box.split(",")))
    elif n.cmd == "transcribe":
        transcribe(n.video, n.model, n.out, n.device, n.compute_type)


if __name__ == "__main__":
    main()
