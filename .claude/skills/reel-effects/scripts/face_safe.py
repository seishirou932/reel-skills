#!/usr/bin/env python3
"""顔を検出して、テロップが顔にかからない位置(marginv / top)を自動で割り当てる。

usage: python3 face_safe.py DRAFT.mp4 captions.json -o captions_placed.json [--pad 40] [--debug DIR]
  DRAFT.mp4     : テロップを入れる前の下書き(完成と同じタイムライン)
  captions.json : reel-captions 形式。同じ start/end のテキストは1つのブロックとして縦に積む
                  (リストの順に上から)。"top"/"marginv"/"pos" を指定済みの項目は動かさない。
出力の各テキストに "marginv"(顔の下に置く) または "top"(顔の上に置く) が入る。
必要: pip install "opencv-python-headless<5"
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "reel-captions", "scripts"))
from make_ass import STYLES, BOX_STYLES, wrap  # noqa: E402

W, H = 1080, 1920
UI_BOTTOM = 420   # 下からこの範囲はリールのUI(キャプション・音源表示)に隠れる
UI_TOP = 250      # 上からこの範囲はUIに隠れる


def detect(video, fps=4):
    import cv2
    import numpy as np
    casc = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
    prof = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_profileface.xml"))
    sw, sh_ = 360, 640
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf",
                        f"fps={fps},scale={sw}:{sh_},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    frames = np.frombuffer(p.stdout, np.uint8).reshape(-1, sh_, sw)
    out = []
    for i, f in enumerate(frames):
        boxes = list(casc.detectMultiScale(f, 1.1, 5, minSize=(50, 50)))
        if not boxes:
            boxes = list(prof.detectMultiScale(f, 1.1, 4, minSize=(50, 50)))
            boxes += [(sw - x - w, y, w, h) for x, y, w, h in prof.detectMultiScale(f[:, ::-1], 1.1, 4, minSize=(50, 50))]
        t = i / fps
        if boxes:
            x, y, w, h = max(boxes, key=lambda b: b[2] * b[3])
            k = W / sw
            # Haarの検出枠は額〜顎下。上は髪の分だけ、下は少しだけ広げる
            out.append({"t": round(t, 3), "x0": (x - 0.1 * w) * k, "x1": (x + 1.1 * w) * k,
                        "y0": (y - 0.3 * h) * k, "y1": (y + 1.06 * h) * k})
        else:
            out.append({"t": round(t, 3)})
    return out


def text_height(it, wrap_n):
    st = STYLES[it.get("style", "telop")]
    size, bord = st[0], st[5]
    n = it.get("wrap", max(wrap_n - 2, 0) if it.get("style") in ("hook", "emphasis") else wrap_n)
    lines = wrap(it["text"].replace("\\n", "\n"), n).count("\n") + 1
    pad = 2 * bord if it.get("style") in BOX_STYLES else bord
    return lines * size * 1.18 + pad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("captions")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--pad", type=int, default=36, help="顔とテロップの間の余白(px)")
    ap.add_argument("--gap", type=int, default=14, help="積み重ねるテロップ同士の間隔(px)")
    ap.add_argument("--faces", default=None, help="顔検出結果をJSONで保存")
    a = ap.parse_args()
    data = json.load(open(a.captions, encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    wrap_n = data.get("wrap", 12) if isinstance(data, dict) else 12
    faces = detect(a.video)
    if a.faces:
        json.dump(faces, open(a.faces, "w"), indent=1)

    groups = {}
    for it in items:
        if it.get("type", "text") != "text" or any(k in it for k in ("top", "marginv", "pos")):
            continue
        groups.setdefault((round(it["start"], 2), round(it["end"], 2)), []).append(it)

    for (s, e), grp in groups.items():
        fs = [f for f in faces if s - 0.1 <= f["t"] <= e + 0.1 and "y0" in f]
        heights = [text_height(it, wrap_n) for it in grp]
        block = sum(heights) + a.gap * (len(grp) - 1)
        if not fs:  # 顔なし → 下寄りの定位置
            bottom = H - 560
        else:
            # 手が重なった瞬間などの外れ値に引っ張られないよう、上下とも分位点で取る
            import numpy as np
            fy0 = float(np.percentile([f["y0"] for f in fs], 15))
            fy1 = float(np.percentile([f["y1"] for f in fs], 85))
            below_room = (H - UI_BOTTOM) - (fy1 + a.pad)
            above_room = (fy0 - a.pad) - UI_TOP
            if below_room >= block:
                # 顔のすぐ下〜下のUIの間の、上寄り1/3あたりに置く
                top = fy1 + a.pad + (below_room - block) * 0.25
                bottom = top + block
            elif above_room >= block:
                bottom = fy0 - a.pad
            else:  # どちらも足りない → 広い方に寄せる
                bottom = (H - UI_BOTTOM) if below_room >= above_room else UI_TOP + block
        # 下から順に marginv を割り当てる (リストの最後の要素が一番下)
        y = bottom
        for it, h in reversed(list(zip(grp, heights))):
            it["marginv"] = int(round(H - y))
            y -= h + a.gap
        print(f"{s:6.2f}-{e:6.2f}s  {len(grp)}行ブロック → 下端 y={int(bottom)}"
              + ("" if fs else " (顔なし)"))
    json.dump(data, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
