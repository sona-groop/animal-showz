#!/usr/bin/env python3
"""Make the sounds of the things you do: eating, baths, the salon, the spa...

Most are short parts of real recordings that are free to share, from Wikimedia
Commons. tools/activity_sounds.json lists who made each one and its license,
and this script adds them to CREDITS.txt, as their licenses ask. Where no free
recording was found, the sound is made here with numpy.

Output: 24-bit, 48,000 Hz, stereo, uncompressed WAV.
Needs: python3 with numpy, and ffmpeg. Downloads go to tools/.sound-cache.
Run:        python3 tools/make_activity_sounds.py
Only some:  python3 tools/make_activity_sounds.py cuddle fetch
"""

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import wave

import numpy as np

RATE = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, ".sound-cache")
UA = {"User-Agent": "Mozilla/5.0 GameSounds/1.0 (makes game sounds from free recordings)"}
INFO = json.load(open(os.path.join(HERE, "activity_sounds.json"), encoding="utf-8"))
USED = {}      # sound file -> recordings in it
NOW = [""]
RNG = np.random.default_rng(5)


def fetch(title):
    os.makedirs(CACHE, exist_ok=True)
    url = INFO[title]["url"]
    path = os.path.join(CACHE, urllib.parse.unquote(url.rsplit("/", 1)[-1]))
    for attempt in range(4):
        if os.path.exists(path):
            return path
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
            with open(path + ".part", "wb") as f:
                f.write(data)
            os.replace(path + ".part", path)
        except OSError:
            time.sleep(10)
    return path


def band(x, low, high):
    """Keeps the tones between low and high (Hz), with soft edges."""
    s = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    s *= 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)
    return np.fft.irfft(s, len(x))


def fade(x, a=0.03, b=0.15):
    x = x.copy()
    i, o = min(int(a * RATE), len(x) // 2), min(int(b * RATE), len(x) // 2)
    x[:i] *= np.linspace(0, 1, i)
    x[len(x) - o:] *= np.linspace(1, 0, o)
    return x


def level(x, loud=0.12):
    """The same loudness for every sound, and never clipping."""
    env = np.sqrt(np.convolve(x ** 2, np.ones(2400) / 2400, mode="same"))
    x = x * loud / max(np.percentile(env, 90), 1e-6)
    peak = np.abs(x).max()
    return np.tanh(x / 0.8) * 0.8 if peak > 0.8 else x


def rec(title, start, length, low=80, high=14000, pitch=1.0, loud=0.12):
    """Part of a real recording. pitch below 1 is deeper and slower."""
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(length * pitch), "-i", fetch(title),
           "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, check=True, capture_output=True).stdout, np.float32).astype(float)
    if pitch != 1.0:
        x = np.interp(np.arange(0, len(x) - 1, pitch), np.arange(len(x)), x)
    if title not in USED.setdefault(NOW[0], []):
        USED[NOW[0]].append(title)
    return level(fade(band(x, low, high)), loud)


def mix(*parts):
    """parts: (seconds from the start, sound)."""
    n = max(int(at * RATE) + len(x) for at, x in parts)
    out = np.zeros(n)
    for at, x in parts:
        i = int(at * RATE)
        out[i:i + len(x)] += x
    return out


def tone(freq, length, decay, vol=0.2):
    t = np.arange(int(length * RATE)) / RATE
    return fade(np.sin(2 * np.pi * freq * t) * np.exp(-t * decay) * vol, 0.004)


def hiss(length, low, high, decay=0.0, vol=0.2):
    n = int(length * RATE)
    x = band(RNG.normal(0, 1, n), low, high)
    return x / np.abs(x).max() * vol * np.exp(-np.arange(n) / RATE * decay)


def click(low, high, vol=0.4, decay=90):
    return hiss(0.08, low, high, decay, vol)


def bowl(freq, length=4.0, vol=0.14):
    """A singing bowl: a few tones that ring for a long time and slowly beat."""
    return fade(mix(*[(0, tone(freq * r + d, length, k, vol * v)) for r, k, v in ((1, .7, 1), (2.71, 1.1, .5), (5.2, 2, .22)) for d in (0, 1.3)]), 0.02, 0.6)


def snip():
    return mix((0, hiss(0.09, 3000, 9000, 25, 0.12)), (0.09, click(2500, 11000, 0.4)), (0.095, tone(4200, 0.09, 45, 0.08)))


def bounces():
    at, gap, vol, parts = 0.55, 0.42, 0.45, [(0, fade(hiss(0.35, 500, 3000, 3, 0.2), 0.12, 0.15))]
    while gap > 0.07:
        parts.append((at, mix((0, tone(170, 0.1, 40, vol)), (0, click(300, 2500, vol * 0.6)))))
        at, gap, vol = at + gap, gap * 0.72, vol * 0.75
    return mix(*parts)


def tune():
    """Two bars of a happy little dance, made for this game."""
    beat, parts = 0.25, []
    for i in range(16):
        parts.append((i * beat, hiss(0.05, 6000, 14000, 60, 0.09)))
        if i % 4 == 0:
            parts.append((i * beat, tone(75, 0.18, 18, 0.4)))
        if i % 4 == 2:
            parts.append((i * beat, hiss(0.14, 900, 6000, 25, 0.22)))
    for i, n in enumerate([0, 4, 7, 12, 9, 7, 4, 7, 5, 9, 12, 9, 7, 4, 2, 0]):
        f = 392 * 2 ** (n / 12)
        parts.append((i * beat, mix((0, tone(f, 0.24, 9, 0.16)), (0, tone(f * 2, 0.24, 14, 0.07)))))
    for i, n in enumerate([0, 0, 5, 7]):
        parts.append((i * 4 * beat, tone(98 * 2 ** (n / 12), 0.9, 2.5, 0.2)))
    return mix(*parts)


def zipper():
    parts = [(0.02 * i + 0.004 * RNG.random(), click(1800 + 45 * i, 9000, 0.16 + 0.004 * i, 200)) for i in range(32)]
    return mix(*parts)


def loop(x, cross=0.6):
    """Blends the end into the start, so it can go round and round."""
    n = int(cross * RATE)
    ramp = np.linspace(0, 1, n)
    x = x.copy()
    x[:n] = x[:n] * np.sqrt(ramp) + x[-n:] * np.sqrt(1 - ramp)
    return x[:-n]


BATH = "Bathtub water splashes.ogg"
RUB = "Frottement-mains.ogg"


def dryer(length):
    return rec("Space heater sound - bjornredtail.ogg", 3, length, 150, 9000, 1.25, 0.08)


def towel(length):
    return rec("Washing and drying ones face.ogg", 14, length, 200, 12000)


def brush(length):
    return rec("Brushing teeth.ogg", 21.5, length, 300, 9000, 0.7)


def swim(length):
    starts = (38.8, 12.0, 30.8, 43.8)
    return mix(*[(0.95 * i, rec(BATH, starts[i % 4], 1.3, 60, 9000, 0.9)) for i in range(max(1, int(length)))])


SOUNDS = {
    # Care in the barn
    "task_bowl": lambda: rec("Box of chocolates and eating one.ogg", 7.4, 2.6, 150, 12000),
    "task_drink": lambda: mix((0, rec("Pouring water in mug in sink.ogg", 14, 1.6)), (1.3, rec("Drinking a glass of wat.ogg", 3.7, 2.2))),
    "task_wash": lambda: mix((0, rec(BATH, 3.3, 1.6)), (1.4, rec(BATH, 21.8, 2.2)), (0.4, rec("Water bubbles chortling.ogg", 1, 2.6, loud=0.06))),
    "task_sleep": lambda: mix((0, rec("Schnarchen 01.ogg", 0.9, 1.6, 60, 6000, loud=0.09)), (1.9, rec("Schnarchen 01.ogg", 5.3, 1.7, 60, 6000, loud=0.09))),
    "task_play": lambda: mix((0, bounces()), (0.9, rec("Heavy breathing 2.ogg", 1, 1.6, 200, 9000, 1.4, 0.07))),
    "task_story": lambda: mix((0, rec("Turning a page.ogg", 1.1, 1.2)), (1.5, rec("Turning a page.ogg", 1.1, 1.1, pitch=1.12))),
    "task_vet": lambda: rec("Laura's heartbeat after exercise.wav", 1, 3, 95, 1500, 1.2, 0.15),  # high enough for small speakers
    "task_stars": lambda: rec("Country night noise.ogg", 12, 3.5, 300, 12000, loud=0.07),
    # Playing together
    "cuddle": lambda: mix((0, rec("Purring cat.oga", 2, 2.6, 30, 5000, loud=0.1)), (0.2, rec(RUB, 1, 1.4, 300, 7000, 0.7, 0.04))),
    "fetch": lambda: mix((0, bounces()), (1.5, rec("Heavy breathing 2.ogg", 1, 1.4, 200, 9000, 1.5, 0.07))),
    "dance": tune,
    "photo": lambda: mix((0, click(1500, 9000, 0.5, 70)), (0.07, click(900, 7000, 0.4, 60)), (0.2, fade(hiss(0.5, 1500, 5000, 1, 0.07)))),
    "clap": lambda: rec("Fireworks end of act applause.ogg", 18, 2.2, 700, 12000, loud=0.09),
    "cheer": lambda: mix((0, rec("Fireworks end of act applause.ogg", 16, 3.2, 700, 12000, loud=0.11)), (0.2, rec("Hurray.ogg", 0, 1.6, 200, 9000, loud=0.07))),
    "walk": lambda: rec("Walkingongravel.ogg", 2, 2.6, 80, 10000),
    "treat": lambda: rec("Box of chocolates and eating one.ogg", 7.5, 1.1, 200, 12000),
    # Dressing up
    "clothes": lambda: mix((0, rec("Hanging laundry.ogg", 3, 1, 200, 9000, loud=0.09)), (0.8, zipper())),
    # The Beauty Salon
    "salon_bath": lambda: mix((0, rec(BATH, 21.8, 2.2)), (0.3, rec("Water bubbles chortling.ogg", 1, 2.2, loud=0.07)), (2.3, dryer(2.2))),
    "salon_brush": lambda: brush(2.6),
    "salon_nails": lambda: mix(*[(0.55 * i, mix((0, click(2000, 9000, 0.5, 120)), (0.03, tone(3100, 0.05, 80, 0.1)))) for i in range(4)]),
    "salon_style": lambda: mix(*[(0.36 * i, snip()) for i in range(5)], (1.9, dryer(1.4))),
    "salon_polish": lambda: mix((0, tone(2600, 0.3, 18, 0.12)), (0.05, tone(3900, 0.2, 25, 0.06)), (0.5, rec(RUB, 2, 1.8, 900, 9000, 1.2, 0.04))),
    "salon_scent": lambda: mix((0, rec("Deodorant spray short.ogg", 0.2, 0.6, 500, 15000, loud=0.08)), (0.9, rec("Deodorant spray short.ogg", 0.3, 0.7, 500, 15000, loud=0.08))),
    # The Pet Spa
    "spa_massage": lambda: mix((0, rec(RUB, 1, 3, 150, 7000, 0.75, 0.09)), (0, bowl(196, 3.5, 0.05))),
    "spa_hottub": lambda: mix((0, rec("Water bubbles chortling.ogg", 1, 3.4, 60, 9000)), (0.2, rec("Fountainnoise.ogg", 5, 3, 200, 6000, loud=0.05))),
    "spa_mud": lambda: mix((0, rec(BATH, 21.5, 1.6, 50, 2500, 0.5, 0.15)), (1.3, rec("Water sloshing in a small bottle.ogg", 1, 1.6, 60, 2500, 0.55, 0.13)), (2.8, rec("Shower.ogg", 6, 1.6, loud=0.07))),
    "spa_steam": lambda: rec("Water vaporizing on hot stones.ogg", 1, 3.6, 200, 13000, loud=0.09),
    "spa_mask": lambda: mix((0, rec("Water sloshing in a small bottle.ogg", 3, 1, 200, 6000, 0.8, 0.08)), (0.9, rec(RUB, 1, 1.4, 300, 6000, 0.8, 0.06)), (2.2, towel(1.2))),
    "spa_towel": lambda: mix((0, rec("Hanging laundry.ogg", 3, 1.4, 150, 8000, 0.9, 0.09)), (1.2, towel(1.8))),
    "spa_swim": lambda: mix((0, swim(3.2)), (0.6, rec("Atmo – Wasserplatsch.mp3", 0, 2.4, loud=0.07))),
    "spa_soak": lambda: mix((0, rec(BATH, 25.8, 1.1)), (0.8, rec(BATH, 30.9, 1.2)), (1.7, rec(RUB, 2, 1.8, 200, 7000, 0.85, 0.08))),
    "spa_bells": lambda: mix((0, bowl(220)), (1.3, bowl(330, 3.6)), (2.6, bowl(277, 3.4))),
    "spa_royal": lambda: mix((0, swim(1.6)), (1.4, rec(RUB, 1, 1.5, 150, 7000, 0.75, 0.09)), (2.8, towel(1.2)), (3.4, bowl(220, 3.5)), (4.2, bowl(330, 3))),
    "amb_spa": lambda: loop(mix((0, rec("Fountainnoise.ogg", 3, 12.6, 200, 5000, 0.8, 0.05)), *[(0.5 + 2.7 * i, bowl(f, 3.6, 0.05)) for i, f in enumerate((220, 277, 330, 247))])),
}


def write(name, x):
    if name.startswith("amb_"):
        x = x * 0.14 / np.abs(x).max()  # soft, behind the words
    else:
        x = fade(x, 0.004, 0.12)
        x = x * 0.75 / max(np.abs(x).max(), 0.75)
    v = np.clip(np.round(x * 8388607.0), -8388608, 8388607).astype("<i4")
    three = v.view(np.uint8).reshape(-1, 4)[:, :3]
    with wave.open(os.path.join(ROOT, "sounds", name + ".wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(np.repeat(three, 2, axis=0).tobytes())


def write_credits():
    path = os.path.join(ROOT, "CREDITS.txt")
    head = "Who recorded the sounds of the things you do\n"
    text = open(path, encoding="utf-8").read().split("\n" + head)[0].rstrip("\n") + "\n\n" + head + "=" * (len(head) - 1) + "\n\n"
    text += ("These sounds use short parts of real recordings from Wikimedia Commons, cleaned\n"
             "up, mixed and sometimes made deeper or higher. The changed sounds are shared\n"
             "under the same licenses. The other sounds were made for this game.\n\n")
    by = {}
    for name, titles in USED.items():
        for t in titles:
            by.setdefault(t, []).append(name + ".wav")
    for t in sorted(by):
        i = INFO[t]
        text += '"%s" by %s, %s. In: %s.\n  https://commons.wikimedia.org/wiki/File:%s\n' % (t, i["artist"], i["license"], ", ".join(by[t]), t.replace(" ", "_"))
    open(path, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    for sound, make in SOUNDS.items():
        if sys.argv[1:] and sound not in sys.argv[1:]:
            continue
        NOW[0] = sound
        x = make()
        write(sound, x)
        print("%s: %.1f seconds" % (sound, len(x) / RATE), flush=True)
    if not sys.argv[1:]:
        write_credits()
