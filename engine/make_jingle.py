"""Generates the page's own jingle (original, synthesized, no samples, no third-party audio).
Run locally when the jingle should change (needs numpy, which the Action does not install):
    python3 engine/make_jingle.py
Writes assets/jingle/main.wav (opening sting at t=0 + a 40 s loopable news bed) and assets/jingle/end.wav
(closing hit). reel.py trims main.wav to the video length and lands end.wav on the last second.

The idea: frame 0 must already move, so the sound starts at 0 too (a rising arpeggio into a hit by ~0.45 s),
then a quiet ticking bed (clock-like 16ths, a soft bass pulse, a pad) that sits under silent on-screen text,
and the same hit at the end so every Reel opens and closes with the page's sound."""
import os, wave
import numpy as np

SR = 44100
BPM = 120
BEAT = 60 / BPM
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "jingle")


def hz(n):                      # MIDI note -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a, d, s=0.0, r=0.0, hold=0.0):
    """Attack / decay to sustain / hold / release envelope, n samples long."""
    t = np.arange(n) / SR
    e = np.zeros(n)
    e[t < a] = t[t < a] / a if a else 1
    m = (t >= a) & (t < a + d)
    e[m] = 1 - (1 - s) * (t[m] - a) / d
    m = (t >= a + d) & (t < a + d + hold)
    e[m] = s
    m = t >= a + d + hold
    e[m] = s * np.exp(-(t[m] - a - d - hold) / max(r, 1e-3))
    return e


def tone(f, dur, shape="saw", detune=0.0):
    t = np.arange(int(dur * SR)) / SR
    out = 0
    for dt in ([0] if not detune else [-detune, 0, detune]):
        ph = 2 * np.pi * f * (1 + dt) * t
        if shape == "sine":
            out = out + np.sin(ph)
        else:                   # band-limited-ish saw from 12 harmonics
            out = out + sum(np.sin(k * ph) / k for k in range(1, 13)) * 0.6
    return out / (1 if not detune else 3)


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x); acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def boom(dur=1.2):
    """Low timpani-like hit: a sine sweeping 90 -> 45 Hz with a fast decay."""
    n = int(dur * SR); t = np.arange(n) / SR
    f = 45 + 45 * np.exp(-t * 18)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)


def chord_hit(notes, dur=1.4):
    x = sum(tone(hz(n), dur, "saw", 0.004) for n in notes) / len(notes)
    x = lowpass(x, 3200)
    return x * env(len(x), 0.005, 0.25, 0.35, 0.5, 0.05)


def add(buf, x, at, gain=1.0):
    i = int(at * SR)
    j = min(len(buf), i + len(x))
    buf[i:j] += gain * x[: j - i]


def tick(dur=0.05, bright=True):
    n = int(dur * SR)
    noise = np.random.default_rng(7).standard_normal(n)
    hp = noise - lowpass(noise, 5000 if bright else 2500)
    return hp * np.exp(-np.arange(n) / SR * 90)


def sting():
    buf = np.zeros(int(1.6 * SR))
    # rising arpeggio D4 F4 A4 D5 (D minor), one note every 0.09 s, starting at t=0
    for k, n in enumerate([62, 65, 69, 74]):
        x = lowpass(tone(hz(n), 0.22, "saw", 0.003), 4000)
        add(buf, x * env(len(x), 0.003, 0.12, 0.2, 0.05), k * 0.09, 0.45)
    add(buf, chord_hit([50, 57, 62, 65, 69, 76]), 0.40, 0.8)     # Dm(add9) hit at 0.40 s
    add(buf, boom(), 0.40, 0.9)
    return buf


def bed(seconds=40.0):
    n = int(seconds * SR)
    buf = np.zeros(n)
    bar = 4 * BEAT
    prog = [[50, 57, 62, 65], [46, 53, 58, 62], [41, 53, 57, 60], [48, 55, 60, 64]]   # Dm Bb F C
    t = 0.0; b = 0
    while t < seconds:
        notes = prog[b % 4]
        pad = sum(tone(hz(m), bar + 0.3, "saw", 0.006) for m in notes[1:]) / 3
        pad = lowpass(pad, 900) * env(int((bar + 0.3) * SR), 0.25, 0.3, 0.8, 0.25, bar - 0.6)
        add(buf, pad, t, 0.16)
        for q in range(4):      # bass pulse on every beat, root note an octave down
            x = tone(hz(notes[0] - 12), BEAT * 0.9, "sine")
            add(buf, x * env(len(x), 0.004, 0.18, 0.25, 0.08), t + q * BEAT, 0.42)
        for s16 in range(16):   # clock-like 16th ticks, accents on the beat
            add(buf, tick(bright=s16 % 4 != 0), t + s16 * BEAT / 4, 0.10 if s16 % 4 else 0.16)
        t += bar; b += 1
    return buf


def end_hit():
    buf = np.zeros(int(1.8 * SR))
    add(buf, chord_hit([50, 57, 62, 66, 69, 74], 1.6), 0.0, 0.85)   # resolves to D major
    add(buf, boom(1.6), 0.0, 0.9)
    return buf


def write(path, x, peak_db=-1.0):
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (peak_db / 20)
    st = np.stack([x, x], axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    s, b = sting(), bed()
    main = np.zeros(len(b) + int(0.5 * SR))
    add(main, b * 1.5, 0.9)                     # bed fades in under the tail of the sting
    fade = np.minimum(1, np.arange(int(0.6 * SR)) / (0.6 * SR))
    main[int(0.9 * SR): int(1.5 * SR)] *= np.maximum(fade, 0.35)
    add(main, s, 0.0, 1.0)
    write(os.path.join(OUT, "main.wav"), main, -1.0)
    write(os.path.join(OUT, "end.wav"), end_hit(), -1.5)
    print("wrote", OUT)
