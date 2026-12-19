#!/usr/bin/env python3
"""著作権フリーのオリジナルBGMをその場で作曲・書き出す (numpy/scipy のみ)。
外部の音源サイトに接続できないときや、権利を気にせず使えるBGMが欲しいときに使う。

usage: python3 gen_bgm.py STYLE -o out.mp3 [--seconds 24] [--bpm N] [--seed 1]
STYLE:
  pop        明るいアップテンポ (既定124BPM) — 4つ打ち、ポンピングするシンセ。テンポ系・ハウツー・Before/After
  lofi       チル・ローファイ (既定82BPM) — スウィングするビート、エレピ、レコードノイズ。Vlog・カフェ・日常
  cinematic  エモーショナル (既定84BPM) — ピアノのアルペジオ、ストリングス、後半で盛り上がる。ストーリー・感動系
  chic       落ち着き＋引き込み (既定112BPM) — ハーフタイムの柔らかいビート、マリンバ/ベル風の短いフレーズ
             (シンコペーション)、温かいサブベース、9thコード。上質なサロン・ブランド紹介。
             --marks groove=12.33,break=30.53,outro=35.33 で展開の位置を動画に合わせられる
             (intro: 音がだんだん開く → groove の直前にライザーと柔らかいインパクト → break で
             ドラムが抜けて余白 → outro でピアノで静かに着地)
出力と同名の .json に BPM と小節の頭の時刻を書く(ビート同期カット用)。
"""
import argparse, json, os, subprocess, tempfile
import numpy as np
from scipy.signal import butter, lfilter, fftconvolve

SR = 44100


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a=0.005, d=0.3, s=0.0, r=0.05, hold=None):
    t = np.arange(n) / SR
    e = np.minimum(t / max(a, 1e-4), 1.0)
    if hold is None:
        return e * np.exp(-t / d) * (1 - s) + e * s
    e = e * np.where(t < hold, 1.0, np.exp(-(t - hold) / r))
    return e


def lp(x, fc, order=2):
    b, a = butter(order, min(fc, SR / 2 - 100), fs=SR)
    return lfilter(b, a, x)


def hp(x, fc, order=2):
    b, a = butter(order, fc, btype="high", fs=SR)
    return lfilter(b, a, x)


def reverb(x, sec=1.6, wet=0.25, seed=0):
    rng = np.random.default_rng(seed)
    n = int(sec * SR)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / (sec / 5))
    ir = lp(ir, 6000)
    y = fftconvolve(x, ir)[: len(x)]
    y /= (np.abs(y).max() + 1e-9)
    return x * (1 - wet) + y * wet * np.abs(x).max()


class Track:
    def __init__(self, seconds):
        self.n = int(seconds * SR)
        self.buf = np.zeros(self.n)

    def add(self, sig, t, gain=1.0):
        i = int(t * SR)
        if i >= self.n:
            return
        j = min(self.n, i + len(sig))
        self.buf[i:j] += sig[: j - i] * gain


# ---- 音色 ----
def kick(dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)


def snare(rng, dur=0.22, tone=190):
    n = int(dur * SR); t = np.arange(n) / SR
    nz = hp(rng.standard_normal(n), 1200) * np.exp(-t / 0.05)
    return 0.6 * nz + 0.4 * np.sin(2 * np.pi * tone * t) * np.exp(-t / 0.03)


def clap(rng, dur=0.25):
    n = int(dur * SR); t = np.arange(n) / SR
    e = sum(np.exp(-np.maximum(t - k * 0.011, 0) / 0.008) * (t >= k * 0.011) for k in range(3))
    e += np.exp(-t / 0.08) * 0.6
    return hp(lp(rng.standard_normal(n), 5000), 900) * e * 0.7


def hat(rng, dur=0.05, open_=False):
    n = int((0.25 if open_ else dur) * SR); t = np.arange(n) / SR
    return hp(rng.standard_normal(n), 7000, 4) * np.exp(-t / (0.08 if open_ else 0.015))


def saw(f, n, detune=(0.0,)):
    t = np.arange(n) / SR
    return sum(2 * ((t * f * (1 + d)) % 1.0) - 1 for d in detune) / len(detune)


def epiano(m, dur, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = mf(m)
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.3)
    x *= 1 + 0.15 * np.sin(2 * np.pi * 4.5 * t)
    return x * env(n, 0.004, 1.2) * vel


def piano(m, dur, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = mf(m)
    x = sum((0.6 ** k) * np.sin(2 * np.pi * f * (k + 1) * t * (1 + 0.0004 * k)) *
            np.exp(-t * (1.2 + k * 0.9)) for k in range(6))
    return x * env(n, 0.002, 10) * vel


def pad(ms, dur, cutoff=1800, attack=0.4):
    n = int(dur * SR)
    x = sum(saw(mf(m), n, (-0.004, 0.0, 0.005)) for m in ms) / len(ms)
    x = lp(x, cutoff)
    t = np.arange(n) / SR
    e = np.minimum(t / attack, 1.0) * np.minimum((dur - t) / 0.15, 1.0).clip(0)
    return x * e


def bass(m, dur, cutoff=500):
    n = int(dur * SR)
    x = lp(saw(mf(m), n), cutoff) * 0.7 + 0.5 * np.sin(2 * np.pi * mf(m) * np.arange(n) / SR)
    return x * env(n, 0.005, 10, hold=dur * 0.85, r=0.02)


# ---- 曲 ----
def song_pop(sec, bpm, rng):
    b = 60 / bpm; bar = 4 * b
    prog = [[60, 64, 67], [55, 59, 62, 67], [57, 60, 64], [53, 57, 60, 65]]  # C G Am F
    roots = [36, 43, 45, 41]
    drums, music = Track(sec), Track(sec)
    nbars = int(np.ceil(sec / bar))
    pump = np.ones(drums.n)
    for bi in range(nbars):
        t0 = bi * bar; ch = prog[bi % 4]
        build = (bi % 8 == 7)
        for k in range(4):
            tb = t0 + k * b
            drums.add(kick(), tb, 1.0)
            i = int(tb * SR); L = int(0.22 * SR)
            if i < len(pump):
                pump[i:i + L] = np.minimum(pump[i:i + L], 0.35 + 0.65 * np.linspace(0, 1, len(pump[i:i + L])) ** 0.7)
            drums.add(lp(hat(rng, open_=True), 11000), tb + b / 2, 0.22)
            if k in (1, 3):
                drums.add(clap(rng), tb, 0.8)
        for k in range(8):
            drums.add(hat(rng), t0 + k * b / 2 + b / 4, 0.18)
        if build:
            for k in range(8):
                drums.add(snare(rng), t0 + 2 * b + k * b / 4, 0.25 + 0.06 * k)
        # コードのスタブ (裏拍) + パッド
        for k in range(8):
            if k % 2 == 1 or k in (0, 3):
                for m in ch:
                    music.add(lp(saw(mf(m + 12), int(0.18 * SR), (-0.006, 0.006)), 3500) *
                              env(int(0.18 * SR), 0.003, 0.08), t0 + k * b / 2, 0.22)
        music.add(pad([m for m in ch], bar, 1400, 0.05), t0, 0.35)
        for k in range(8):
            music.add(bass(roots[bi % 4] + (12 if k % 2 else 0), b / 2 * 0.9), t0 + k * b / 2, 0.55)
        # トップのメロディ (シンプルな繰り返し)
        mel = [ch[-1] + 12, ch[-2] + 12, ch[-1] + 12, ch[0] + 24]
        for k, m in enumerate(mel):
            music.add(piano(m, b * 1.5, 0.5), t0 + k * b + (b / 2 if k == 3 else 0), 0.3)
    music.buf *= pump
    return drums.buf * 0.8 + reverb(music.buf, 1.2, 0.2)


def song_lofi(sec, bpm, rng):
    b = 60 / bpm; bar = 4 * b; sw = b * 0.58  # スウィング
    prog = [[50, 53, 57, 60, 64], [55, 59, 62, 65, 69], [48, 52, 55, 59, 62], [45, 48, 52, 55, 59]]  # Dm9 G13 Cmaj9 Am9
    roots = [38, 43, 36, 33]
    drums, music = Track(sec), Track(sec)
    for bi in range(int(np.ceil(sec / bar))):
        t0 = bi * bar
        for tk in (0, 2.5 * b if bi % 2 else 2.0 * b + sw):
            drums.add(lp(kick(0.4), 2500), t0 + tk, 0.9)
        for k in (1, 3):
            drums.add(lp(snare(rng, 0.25, 170), 4000), t0 + k * b + 0.01, 0.55)
        for k in range(4):
            drums.add(lp(hat(rng), 9000), t0 + k * b, 0.12)
            drums.add(lp(hat(rng), 9000), t0 + k * b + sw, 0.08)
        ch = prog[bi % 4]
        for j, m in enumerate(ch):  # 少しずつずらして弾く
            music.add(epiano(m, bar, 0.5), t0 + j * 0.018 + (0.0 if bi % 2 else b * 0.06), 0.32)
        music.add(bass(roots[bi % 4], b * 1.8, 300), t0, 0.7)
        music.add(bass(roots[bi % 4] + 7, b * 0.9, 300), t0 + 2.5 * b, 0.5)
        if bi % 2 == 1:
            for k, m in enumerate([ch[-1] + 12, ch[-2] + 12, ch[-3] + 12]):
                music.add(epiano(m, b, 0.35), t0 + 2 * b + k * sw * 0.9, 0.3)
    mix = drums.buf * 0.75 + reverb(lp(music.buf, 3500), 1.4, 0.3)
    crackle = (rng.random(len(mix)) > 0.9993) * rng.standard_normal(len(mix)) * 0.25
    hiss = lp(rng.standard_normal(len(mix)), 3000) * 0.012
    t = np.arange(len(mix)) / SR
    wow = 1 + 0.02 * np.sin(2 * np.pi * 0.5 * t)
    return lp(mix * wow, 5500) + lp(crackle, 4000) + hiss


def song_cinematic(sec, bpm, rng):
    b = 60 / bpm; bar = 4 * b
    prog = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
    roots = [33, 29, 36, 31]
    perc, music = Track(sec), Track(sec)
    nbars = int(np.ceil(sec / bar))
    for bi in range(nbars):
        t0 = bi * bar; ch = prog[bi % 4]
        intensity = min(1.0, 0.35 + bi / max(nbars - 2, 1))
        arp = [ch[0], ch[1], ch[2], ch[1] + 12 if False else ch[0] + 12, ch[2], ch[1], ch[2] + 12 - 12, ch[1]]
        for k, m in enumerate(arp):
            music.add(piano(m + 12, b * 1.2, 0.55 + 0.1 * (k == 0)), t0 + k * b / 2, 0.35)
        music.add(piano(roots[bi % 4] + 12, bar, 0.8), t0, 0.4)
        music.add(pad([m for m in ch] + [ch[0] + 12], bar + 0.2, 900 + 2500 * intensity, 0.8), t0,
                  0.25 * intensity)
        if bi >= nbars // 2 - 1:
            music.add(bass(roots[bi % 4], bar * 0.95, 250), t0, 0.5 * intensity)
            boom = lp(kick(1.2), 400) * 1.2
            perc.add(boom, t0, 0.9)
            perc.add(boom, t0 + 2.5 * b, 0.5)
            perc.add(lp(snare(rng, 0.5, 120), 2500), t0 + 2 * b, 0.45 * intensity)
        if bi == nbars // 2 - 2:  # 盛り上がり前のライザー
            n = int(bar * SR); t = np.arange(n) / SR
            riser = lp(hp(rng.standard_normal(n), 1500), 7000) * (t / bar) ** 3
            perc.add(riser, t0, 0.06)
    return reverb(music.buf, 2.8, 0.38, 1) + reverb(perc.buf, 1.8, 0.25, 2)


def pluck(m, dur, vel=1.0, bright=1.0):
    """マリンバ/ベル風の短い音 (基音＋非整数倍音が速く減衰)。"""
    n = int(dur * SR); t = np.arange(n) / SR; f = mf(m)
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.45)
         + 0.35 * bright * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t / 0.06)
         + 0.18 * bright * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.12))
    return x * env(n, 0.002, 10) * vel


def shaker(rng, vel=1.0):
    n = int(0.07 * SR); t = np.arange(n) / SR
    e = np.minimum(t / 0.012, 1) * np.exp(-t / 0.025)
    return hp(lp(rng.standard_normal(n), 9000), 4500) * e * vel


def rim(rng):
    n = int(0.08 * SR); t = np.arange(n) / SR
    return (0.6 * np.sin(2 * np.pi * 1750 * t) * np.exp(-t / 0.012)
            + 0.5 * hp(rng.standard_normal(n), 2500) * np.exp(-t / 0.008))


def sub(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR; f = mf(m)
    x = np.sin(2 * np.pi * f * t) + 0.15 * np.sin(2 * np.pi * 2 * f * t)
    return x * np.minimum(t / 0.02, 1) * np.minimum((dur - t) / 0.08, 1).clip(0)


def song_chic(sec, bpm, rng, marks=None):
    b = 60 / bpm; bar = 4 * b
    marks = marks or {}
    g0 = marks.get("groove", bar * 4)           # ビートが入る
    br = marks.get("break", sec * 0.72)         # ドラムが抜ける
    ou = marks.get("outro", sec * 0.84)         # 着地
    prog = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 67], [48, 52, 55, 59, 62], [55, 57, 62, 64, 69]]
    roots = [33, 29, 36, 31]                    # Am9 Fmaj9 Cmaj9 G6/9
    drums, music, hook, fx = Track(sec), Track(sec), Track(sec), Track(sec)
    rhythm = [0.0, 0.75, 1.5, 2.5, 3.0]         # シンコペーションの位置(拍)
    for bi in range(int(np.ceil(sec / bar))):
        t0 = bi * bar; ch = prog[bi % 4]; r = roots[bi % 4]
        sect = "intro" if t0 + bar <= g0 + 1e-3 else ("groove" if t0 < br - 1e-3 else
                                                     ("break" if t0 < ou - 1e-3 else "outro"))
        # パッド (常に)
        music.add(pad([m for m in ch[:4]], bar + 0.3, 1100 if sect != "break" else 1600, 0.6), t0,
                  0.16 if sect != "break" else 0.22)
        # フック: 高い音域の和音構成音をシンコペーションで
        tones = [ch[4] + 12, ch[2] + 12, ch[3] + 12, ch[4] + 12, ch[1] + 24]
        if bi % 2 == 1:
            tones = [ch[3] + 12, ch[4] + 12, ch[2] + 12, ch[1] + 24, ch[4] + 12]
        if sect == "outro":
            rhythm_o = [0.0, 1.5, 3.0]
            for k, tb in enumerate(rhythm_o):
                hook.add(pluck(tones[k], b * 2, 0.8, 0.6), t0 + tb * b, 0.28)
        else:
            for k, tb in enumerate(rhythm):
                hook.add(pluck(tones[k], b * 1.6, 0.85 if k == 0 else 0.65), t0 + tb * b,
                         0.34 if sect != "break" else 0.26)
        # ピアノ (和音を柔らかく、拍頭)
        for j, m in enumerate(ch[:4]):
            music.add(piano(m, bar * 1.2, 0.5), t0 + j * 0.012, 0.16 if sect != "outro" else 0.24)
        # ベース
        if sect in ("groove", "outro") or (sect == "intro" and t0 >= g0 - 2 * bar):
            music.add(sub(r, b * 1.7), t0, 0.5)
            music.add(sub(r + 7 if bi % 2 else r + 12, b * 1.2), t0 + 2.5 * b, 0.35)
        # ドラム (ハーフタイム)
        for k in range(16):                      # シェイカー 16分
            tt = t0 + k * b / 4
            if sect == "outro" and tt > ou + 2 * bar:
                break
            acc = 1.0 if k % 4 == 2 else (0.55 if k % 2 else 0.4)
            lvl = {"intro": 0.10 if t0 >= g0 - 2 * bar else 0.05, "groove": 0.14,
                   "break": 0.06, "outro": 0.06}[sect]
            drums.add(shaker(rng, acc), tt, lvl)
        if sect == "groove":
            drums.add(lp(kick(0.4), 1400), t0, 0.75)
            drums.add(lp(kick(0.4), 1400), t0 + 2.5 * b, 0.45)
            drums.add(lp(rim(rng), 6000), t0 + 2 * b, 0.35)   # ハーフタイムの3拍目
            if bi % 2 == 1:
                drums.add(lp(rim(rng), 6000), t0 + 3.75 * b, 0.18)
    # groove の直前: ライザー → 柔らかいインパクト (ブーム＋ベル)
    n = int(bar * SR); t = np.arange(n) / SR
    fx.add(lp(hp(rng.standard_normal(n), 1800), 8000) * (t / bar) ** 3, max(g0 - bar, 0), 0.07)
    fx.add(lp(kick(1.4), 300), g0, 0.9)
    fx.add(pluck(prog[0][4] + 24, 2.0, 1.0, 1.0), g0, 0.3)
    # break の頭はシンバルの逆再生風スウェルで余白へ
    sw = lp(hp(rng.standard_normal(int(1.2 * SR)), 3000), 9000) * np.linspace(0, 1, int(1.2 * SR)) ** 2
    fx.add(sw, max(br - 1.2, 0), 0.05)
    # 最後の和音を長く
    fx.add(sum(piano(m, 4.0, 0.55) for m in [45, 57, 64, 67, 71]) / 3, max(sec - 4.5, ou), 0.35)
    # intro: ローパスがだんだん開く
    mus = music.buf + hook.buf
    ramp = np.clip(np.arange(len(mus)) / SR / max(g0, 0.1), 0, 1) ** 1.5
    mus = lp(mus, 900) * (1 - ramp) + mus * ramp
    return (reverb(mus, 2.2, 0.3, 3) + drums.buf * 0.9 + reverb(fx.buf, 2.0, 0.35, 4))


STYLES = {"pop": (song_pop, 124), "lofi": (song_lofi, 82), "cinematic": (song_cinematic, 84),
          "chic": (song_chic, 112)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("style", choices=STYLES)
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--seconds", type=float, default=24)
    ap.add_argument("--bpm", type=float, default=None)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--marks", default="", help="chic: groove=12.33,break=30.53,outro=35.33 (秒)")
    a = ap.parse_args()
    fn, default_bpm = STYLES[a.style]
    bpm = a.bpm or default_bpm
    rng = np.random.default_rng(a.seed)
    tail = 2.0
    if a.style == "chic":
        marks = {k: float(v) for k, v in (m.split("=") for m in a.marks.split(",") if m)}
        x = fn(a.seconds + tail, bpm, rng, marks)[: int((a.seconds + tail) * SR)]
    else:
        x = fn(a.seconds + tail, bpm, rng)[: int((a.seconds + tail) * SR)]
    x = hp(x, 30)
    stereo = np.stack([x, np.roll(x, int(0.012 * SR)) * 0.9 + x * 0.1], 1)  # 少し広がりを付ける
    stereo /= np.abs(stereo).max() / 0.89
    stereo = stereo[: int(a.seconds * SR)]
    fo = int(1.0 * SR)
    stereo[-fo:] *= np.linspace(1, 0, fo)[:, None]
    pcm = (stereo * 32767).astype("<i2").tobytes()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2",
                    "-i", "-", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                    "-b:a", "256k", a.out], input=pcm, check=True)
    bar = 240 / bpm
    meta = {"style": a.style, "bpm": bpm, "beat": round(60 / bpm, 4), "bar": round(bar, 4),
            "seconds": a.seconds,
            "bar_starts": [round(i * bar, 3) for i in range(int(a.seconds / bar) + 1)],
            "license": "Generated by gen_bgm.py — original, royalty-free"}
    json.dump(meta, open(os.path.splitext(a.out)[0] + ".json", "w"), indent=2)
    print(f"wrote {a.out}  ({a.style}, {bpm} BPM, 1拍 {60 / bpm:.3f}s, 1小節 {bar:.3f}s)")


if __name__ == "__main__":
    main()
