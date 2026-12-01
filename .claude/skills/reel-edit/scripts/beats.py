#!/usr/bin/env python3
"""BGM のテンポ(BPM)と拍の時刻を検出し、ビートに合わせたカット点を提案する。

usage: python3 beats.py bgm.mp3 [--start 0] [--length 15] [--every 2] [-o beats.json]
  --start  : BGM の使用開始位置(秒)。プランの bgm.start と同じ値にする
  --length : リールの尺(秒)
  --every  : 何拍ごとにカットするか (速いテンポ=2, 普通=4)
必要: pip install librosa
"""
import argparse, json, os, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--length", type=float, default=15.0)
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--bpm", type=float, default=None,
                    help="BPMが分かっていれば指定 (検出が倍/半分/2/3にずれるのを防ぐ)")
    a = ap.parse_args()

    # gen_bgm.py で作った曲なら、同名 .json の正確な BPM で拍グリッドを作る
    side = os.path.splitext(a.audio)[0] + ".json"
    if a.bpm is None and os.path.exists(side):
        a.bpm = json.load(open(side)).get("bpm")
        exact = True
    else:
        exact = False
    if exact and a.bpm:
        beat = 60 / a.bpm
        first = (-a.start) % beat
        beats = [round(first + k * beat, 3) for k in range(int(a.length / beat) + 1)
                 if first + k * beat <= a.length]
        return report(a, a.bpm, beats, [])
    try:
        import librosa
    except ImportError:
        sys.exit("librosa がありません: pip install librosa")

    import numpy as np
    y, sr = librosa.load(a.audio, sr=22050, offset=a.start, duration=a.length + 2)
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    if a.bpm:
        # BPM指定あり: そのテンポの拍グリッドを、オンセットが一番そろう位置に合わせる
        beat = 60 / a.bpm
        low = librosa.onset.onset_strength(y=y, sr=sr, fmax=180, n_mels=32)  # キック基準
        times = librosa.times_like(low, sr=sr)
        best = max(np.arange(0, beat, 0.005), key=lambda ph: float(np.interp(
            np.arange(ph, a.length, beat), times, low).sum()))
        beats = [round(float(t), 3) for t in np.arange(best, a.length, beat)]
        tempo = a.bpm
    else:
        tempo, frames = librosa.beat.beat_track(y=y, sr=sr, units="frames")
        beats = [round(float(t), 3) for t in librosa.frames_to_time(frames, sr=sr)
                 if t <= a.length]
    strong = [round(float(t), 3) for t in librosa.frames_to_time(
        librosa.util.peak_pick(onset, pre_max=7, post_max=7, pre_avg=15, post_avg=15,
                               delta=float(onset.std()), wait=10), sr=sr) if t <= a.length]
    bpm = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
    report(a, bpm, beats, strong)


def report(a, bpm, beats, strong):
    cuts = beats[::a.every]
    if not cuts or cuts[0] > 0.1:
        cuts = [0.0] + cuts
    else:
        cuts[0] = 0.0
    if cuts[-1] < a.length - 0.3:
        cuts.append(a.length)
    durations = [round(cuts[i + 1] - cuts[i], 3) for i in range(len(cuts) - 1)]

    res = {"bpm": round(bpm, 1), "beat_interval": round(60 / bpm, 3) if bpm else None,
           "beats": beats, "strong_onsets": strong,
           "cut_points": cuts, "clip_durations": durations}
    if a.out:
        json.dump(res, open(a.out, "w"), indent=2)
    print(f"BPM ≈ {res['bpm']}  (1拍 {res['beat_interval']}s)")
    print(f"{a.every}拍ごとのカット点 ({len(durations)}カット): {cuts}")
    print(f"各クリップの長さ(秒): {durations}")
    print("※ プランの各クリップで (out - in) / speed がこの長さになるようにする")


if __name__ == "__main__":
    main()
