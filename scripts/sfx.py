#!/usr/bin/env python3
"""Synthesized sound effects (no licensing issues): a punchy gunshot for the food-review bite montage.

Usage:  PY sfx.py gunshot <out.wav> [--seed N] [--tail 0.5]
The shot: a bright crack (filtered noise, ~6 ms), a mid body (noise, ~120 ms decay), a low thump (pitch-dropping
sine), and a short room tail. 48 kHz mono, peak -1 dBFS. Different seeds give slightly different shots, so a
montage of several doesn't sound like one sample looped.
"""
import argparse
import wave

import numpy as np

SR = 48000


def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def gunshot(seed=0, tail=0.5):
    rng = np.random.default_rng(seed)
    n = int(SR * (0.25 + tail))
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    crack = (noise - lowpass(noise, 2500)) * np.exp(-t / 0.006) * 1.4
    body = lowpass(noise, 1800 + 300 * rng.random()) * np.exp(-t / (0.11 + 0.03 * rng.random())) * 2.2
    f = 110 * np.exp(-t / 0.05) + 42
    thump = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * 0.9
    room = lowpass(rng.standard_normal(n), 900) * np.exp(-t / (tail / 3)) * 0.35
    room *= np.clip((t - 0.01) / 0.03, 0, 1)
    x = crack + body + thump + room
    x[: int(SR * 0.0015)] *= np.linspace(0, 1, int(SR * 0.0015))
    x = np.tanh(x * 1.6)
    x /= np.abs(x).max() / 10 ** (-1 / 20)
    return x


def write(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('kind', choices=['gunshot'])
    ap.add_argument('out')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--tail', type=float, default=0.5)
    a = ap.parse_args()
    write(a.out, gunshot(a.seed, a.tail))
    print(a.out)
