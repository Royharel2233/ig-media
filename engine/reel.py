"""Turns rendered reel_9x16 slides into a silent-audio MP4 Reel (H.264 + AAC, 30 fps, 1080x1920).
Each slide holds for a time based on its word count (cover <= 2.5 s, other beats 2.5-4 s, the CTA 3 s),
with a slow push-in so the frame is never static and a 0.35 s crossfade between slides."""
import os, subprocess

FPS = 30
XF = 0.35


def duration(slide, idx, n):
    if idx == 0:
        return 2.5                                   # the hook has to land inside ~3 s
    if idx == n - 1:
        return 3.0
    words = len((slide.get("head", "") + " " + " ".join(slide.get("sub", []))).split())
    return max(2.5, min(4.0, 1.0 + words / 4.0))     # ~4 words/s reading speed, beats <= 4 s


def build(frames, slides, out_mp4):
    n = len(frames)
    durs = [duration(s, i, n) for i, s in enumerate(slides)]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for f, d in zip(frames, durs):
        cmd += ["-loop", "1", "-t", f"{d + XF:.2f}", "-i", f]
    cmd += ["-f", "lavfi", "-t", f"{sum(durs) + XF:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]
    fc = []
    for i, d in enumerate(durs):
        frames_n = int((d + XF) * FPS)
        # scale up first so the zoom is smooth, push in 1.00 -> 1.05 over the slide
        fc.append(f"[{i}:v]scale=2160:3840,zoompan=z='1+0.05*on/{frames_n}':x='iw/2-(iw/zoom/2)':"
                  f"y='ih/2-(ih/zoom/2)':d={frames_n}:s=1080x1920:fps={FPS},setsar=1,format=yuv420p[v{i}]")
    last, t = "v0", durs[0]
    for i in range(1, n):
        fc.append(f"[{last}][v{i}]xfade=transition=fade:duration={XF}:offset={t - XF:.2f}[x{i}]")
        last, t = f"x{i}", t + durs[i] - XF
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", f"{n}:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out_mp4]
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    subprocess.run(cmd, check=True)
    return round(t + XF, 1)
