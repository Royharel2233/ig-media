"""Turns reel slides into an MP4 Reel with the page jingle (H.264 + AAC, 30 fps, 1080x1920).

Changed 2026-12-08 after the first Reels reached 3 accounts: a still card with a slow push-in is the
pattern every flop in Ootto's virality data shares ("frame 0 must already move, the claim lands word by
word around 1.2-1.6 s"). Now:
- the cover photo starts 16% zoomed in and pulls back fast (ease-out), so frame 0 is already moving;
- the kicker and the brand are there from frame 0, the heading lands word by word, then the sub lines;
- the other slides push in slowly and build their heading word by word too;
- 0.3 s crossfades between slides.
The text stays still and sharp; only the photo moves under it. Frames are drawn with Pillow (same
layout as the carousel renderer) and piped to ffmpeg."""
import os, subprocess
from PIL import Image, ImageDraw
import render

FPS = 30
XF = 0.3
W, H = 1080, 1920
BOTTOM, TOP = 820, 230          # same safe zone as render.run(reel=True)
ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets", "jingle")
JINGLE, END = os.path.join(ASSETS, "main.wav"), os.path.join(ASSETS, "end.wav")   # made by make_jingle.py


def timeline(L, idx, n):
    """Returns (duration, word_times, sub_times) for one slide, in seconds from the slide start."""
    nw = render.head_words(L)
    nsub = sum(len(p) for p in L["pls"])
    if idx == 0:
        start, step = 0.15, 0.22     # 6 words land by ~1.5 s
    else:
        start, step = 0.10 + XF, 0.16
    wt = [start + k * step for k in range(nw)]
    s0 = wt[-1] + 0.35 if wt else start
    st = [s0 + k * 0.3 for k in range(nsub)]
    done = st[-1] if st else s0
    words = nw + sum(len(" ".join(p).split()) for p in L["pls"])
    if idx == 0:
        dur = max(2.6, done + 1.0)
    elif idx == n - 1:
        dur = max(3.0, done + 1.6)
    else:
        dur = max(2.5, min(4.5, done + 0.6 + words / 6.0))
    return dur, wt, st


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def prepare(s, idx, n, brand):
    L = render.layout(s, W, H, BOTTOM, TOP, brand, mr=84, ml=84, fill=0.75)
    dur, wt, st = timeline(L, idx, n)
    big = render.photo(s["photo"], W, H, s.get("blur", 0), scale=1.18)
    mask = render.shade(W, H, L["top"])
    dark = Image.new("RGB", (W, H), render.DARK)
    cache = {}

    def overlay(words, subs):
        key = (words, subs)
        if key not in cache:
            o = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            render.draw_text(ImageDraw.Draw(o), L, words=words, subs=subs)
            cache[key] = o
        return cache[key]

    def zoom(t):
        if idx == 0:
            return 1.16 - 0.14 * ease(t / 1.6) - 0.02 * (t / dur)   # fast pull-back, then a slow drift
        return 1.0 + 0.06 * (t / dur)

    def frame(t):
        z = zoom(t)
        bw, bh = big.size
        cw, ch = bw / z, bh / z                     # z=1 shows the whole photo, like the still frame
        x0, y0 = (bw - cw) / 2, (bh - ch) * 0.4
        ph = big.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        im = Image.composite(dark, ph, mask).convert("RGBA")
        words = sum(1 for x in wt if x <= t)
        subs = sum(1 for x in st if x <= t)
        return Image.alpha_composite(im, overlay(words, subs)).convert("RGB")

    return dur, frame


def build(slides, brand, out_mp4):
    """slides: job slides with local photo paths. Returns the length in seconds."""
    n = len(slides)
    parts = [prepare(s, i, n, brand) for i, s in enumerate(slides)]
    total = sum(d for d, _ in parts) - XF * (n - 1)
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if os.path.exists(JINGLE) and os.path.exists(END):
        # the page's own jingle: sting from t=0, bed trimmed to the video, closing hit on the last ~1.2 s
        end_at = max(0.0, total - 1.2)
        cmd += ["-i", JINGLE, "-i", END, "-filter_complex",
                f"[1:a]atrim=0:{total:.2f},afade=t=out:st={end_at:.2f}:d=1.0[a1];"
                f"[2:a]adelay={int(end_at * 1000)}|{int(end_at * 1000)}[a2];"
                f"[a1][a2]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-t", f"{total:.2f}", "-movflags", "+faststart", out_mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    starts, t0 = [], 0.0
    for d, _ in parts:
        starts.append(t0); t0 += d - XF
    for k in range(int(total * FPS)):
        t = k / FPS
        i = max(j for j in range(n) if starts[j] <= t)
        im = parts[i][1](t - starts[i])
        if i > 0 and t - starts[i] < XF:      # blend from the previous slide into this one
            prev = parts[i - 1][1](t - starts[i - 1])
            im = Image.blend(prev, im, (t - starts[i]) / XF)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return round(total, 1)
