#!/usr/bin/env python3
"""動画の音声を文字起こしして、make_ass.py 用の captions.json を作る (faster-whisper)。

usage: python3 transcribe.py VIDEO -o captions.json [--model small] [--max-chars 14] [--style telop] [--words]

必要: pip install faster-whisper
      初回はモデルを huggingface.co からダウンロードする(ネットワーク許可が必要)。
"""
import argparse, json, subprocess, sys


def load_audio(path, sr=16000):
    """ffmpeg で 16kHz モノラル float32 に変換して読み込む (PyAV のバージョン差を回避)。"""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1",
                        "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        sys.exit(r.stderr.decode()[-2000:])
    return np.frombuffer(r.stdout, dtype=np.float32)


def split_segment(words, max_chars):
    """単語タイムスタンプを使って、max_chars 文字以内の短いテロップに分割する。"""
    chunks, cur, start, ws = [], "", None, []
    for w in words:
        t = w.word.strip()
        if not t:
            continue
        if start is None:
            start = w.start
        if cur and len(cur) + len(t) > max_chars:
            chunks.append((start, prev_end, cur, ws))
            cur, start, ws = "", w.start, []
        cur += t
        prev_end = w.end
        ws.append({"w": t, "start": round(w.start, 2), "end": round(w.end, 2)})
        if t[-1] in "。！？!?、,":
            chunks.append((start, prev_end, cur.rstrip("、,"), ws))
            cur, start, ws = "", None, []
    if cur:
        chunks.append((start, prev_end, cur, ws))
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--model", default="small", help="tiny/base/small/medium/large-v3")
    ap.add_argument("--lang", default="ja")
    ap.add_argument("--max-chars", type=int, default=14)
    ap.add_argument("--style", default="telop")
    ap.add_argument("--words", action="store_true",
                    help="各テロップに単語ごとの時刻(words)を残す。カラオケ字幕・1語ずつ表示に使う")
    ap.add_argument("--prompt", default=None,
                    help="固有名詞や表記の手がかり (例: 'ジム、プロテイン、筋トレ')")
    a = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("faster-whisper がありません: pip install faster-whisper")

    model = WhisperModel(a.model, device="auto", compute_type="int8")
    prompt = a.prompt  # 例: "ジム、プロテイン、筋トレ。" 表記や固有名詞のヒント
    segs, _ = model.transcribe(load_audio(a.video), language=a.lang, word_timestamps=True,
                               vad_filter=True, initial_prompt=prompt)
    items = []
    for s in segs:
        for st, en, text, ws in split_segment(s.words or [], a.max_chars):
            it = {"start": round(st, 2), "end": round(en + 0.08, 2),
                  "text": text.rstrip("。"), "style": a.style}
            if a.words:
                it["words"] = ws
            items.append(it)
    # 隣り合うテロップの隙間が短ければ詰めて、チラつきを防ぐ
    for i in range(len(items) - 1):
        if items[i + 1]["start"] - items[i]["end"] < 0.25:
            items[i]["end"] = items[i + 1]["start"]
    json.dump({"wrap": a.max_chars, "items": items}, open(a.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"wrote {a.out} ({len(items)} items) — 誤字を確認・修正してから make_ass.py へ")


if __name__ == "__main__":
    main()
