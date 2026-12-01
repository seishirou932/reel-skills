#!/usr/bin/env python3
"""captions.json を SRT に書き出す (Premiere / CapCut / DaVinci 等で読み込める)。

usage: python3 to_srt.py captions.json -o captions.srt [--wrap 0]
  図形(ring/progress)は除外。[[強調]] の記号は外す。改行はテロップと同じ位置で入れる。
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "reel-captions", "scripts"))
from make_ass import wrap, clean, ACC_OPEN, ACC_CLOSE  # noqa: E402


def ts(t):
    ms = int(round(float(t) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("captions"); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--wrap", type=int, default=None, help="改行文字数 (既定はJSONのwrap)")
    a = ap.parse_args()
    data = json.load(open(a.captions, encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    n = a.wrap if a.wrap is not None else (data.get("wrap", 12) if isinstance(data, dict) else 12)
    rows = sorted((it for it in items if it.get("type", "text") == "text"),
                  key=lambda it: float(it["start"]))
    with open(a.out, "w", encoding="utf-8") as f:
        for k, it in enumerate(rows, 1):
            txt = wrap(clean(it["text"]), it.get("wrap", n)) if n else clean(it["text"])
            txt = txt.replace(ACC_OPEN, "").replace(ACC_CLOSE, "")
            f.write(f"{k}\n{ts(it['start'])} --> {ts(it['end'])}\n{txt}\n\n")
    print(f"wrote {a.out} ({len(rows)} subtitles)")


if __name__ == "__main__":
    main()
