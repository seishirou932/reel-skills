#!/usr/bin/env python3
"""リール用の効果音を合成して書き出す (著作権フリー・自作)。

usage: python3 sfx.py OUT_DIR [--kinds whoosh,pop,sparkle,ding,click,swipe]
  whoosh  : シュッ (カット・トランジション)
  swipe   : 短いシュッ (テロップのスライド)
  pop     : ポンッ (テロップ・ステップ番号の登場)
  sparkle : キラーン (締め・ビフォーアフター)
  ding    : チーン (ポイント・正解)
  click   : カチッ (切り替え・数字のカウント)
  impact  : ドンッ (低いインパクト。打ち出し・ロゴの登場・場面の山場)
"""
import argparse, os, wave
import numpy as np
from scipy.signal import butter, lfilter

SR = 48000


def bp(x, lo, hi):
    b, a = butter(2, [lo, hi], btype="band", fs=SR)
    return lfilter(b, a, x)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)


def whoosh(dur=0.45, short=False):
    if short:
        dur = 0.22
    n = int(dur * SR); t = np.arange(n) / SR; rng = np.random.default_rng(1)
    noise = rng.standard_normal(n); out = np.zeros(n)
    # 周波数を上げながら通過させる → 風切り音
    for i in range(0, n, 512):
        f = 300 + 3500 * (i / n) ** 1.3
        out[i:i + 512] = bp(noise[max(0, i - 2048):i + 512], f * 0.7, min(f * 1.4, 20000))[-len(out[i:i + 512]):]
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return out * e


def pop():
    n = int(0.12 * SR); t = np.arange(n) / SR
    f = 900 * np.exp(-t / 0.02) + 300
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.035)


def sparkle():
    n = int(1.2 * SR); t = np.arange(n) / SR; x = np.zeros(n)
    notes = [2093, 2637, 3136, 4186, 3520, 4699]
    for k, f in enumerate(notes):
        i = int(k * 0.055 * SR)
        m = n - i; tt = np.arange(m) / SR
        tone = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.01 * f * tt)) * np.exp(-tt / 0.35)
        x[i:] += tone * (0.9 - 0.08 * k)
    return x * np.minimum(t / 0.002, 1)


def ding():
    n = int(1.0 * SR); t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * t) * a * np.exp(-t / d)
               for f, a, d in [(1318, 1, 0.5), (2637, 0.4, 0.25), (3951, 0.2, 0.12)])


def click():
    n = int(0.04 * SR); rng = np.random.default_rng(2)
    return bp(rng.standard_normal(n), 1500, 6000) * env(n, 0.0005, 0.006)


def impact():
    n = int(1.8 * SR); t = np.arange(n) / SR; rng = np.random.default_rng(3)
    f = 38 + 60 * np.exp(-t / 0.08)                      # 低音が下がりながら響く
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.55)
    hit = bp(rng.standard_normal(n), 60, 1800) * np.exp(-t / 0.05) * 0.6   # 頭のアタック
    air = bp(rng.standard_normal(n), 2000, 9000) * np.exp(-t / 0.35) * 0.08 # 空気感
    return (boom + hit + air) * np.minimum(t / 0.002, 1)


KINDS = {"whoosh": whoosh, "swipe": lambda: whoosh(short=True), "pop": pop,
         "sparkle": sparkle, "ding": ding, "click": click, "impact": impact}


def save(path, x):
    x = x / (np.abs(x).max() + 1e-9) * 0.8
    st = np.stack([x, x], 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--kinds", default=",".join(KINDS))
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    for k in a.kinds.split(","):
        save(os.path.join(a.out_dir, f"sfx_{k}.wav"), KINDS[k]())
        print(f"wrote {a.out_dir}/sfx_{k}.wav")


if __name__ == "__main__":
    main()
