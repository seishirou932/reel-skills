#!/usr/bin/env python3
"""参考動画/素材動画を分析して、編集の設計図(カット割り・尺・音量)を出す。

usage: python3 analyze.py VIDEO [--out DIR] [--threshold 0.3] [--cols 6]
出力: DIR/report.md, DIR/cuts.json, DIR/contact_sheet.jpg, DIR/frames/*.jpg
"""
import argparse, json, os, re, subprocess, sys


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", path])
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr}")
    return json.loads(r.stdout)


def detect_cuts(path, threshold):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-an", "-vf",
             f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def loudness(path):
    r = run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af",
             "ebur128=peak=true", "-f", "null", "-"])
    summary = r.stderr.split("Summary:")[-1] if "Summary:" in r.stderr else ""
    i = re.search(r"I:\s+(-?[0-9.]+) LUFS", summary)
    p = re.search(r"Peak:\s+(-?[0-9.]+) dBFS", summary)
    return (float(i.group(1)) if i else None, float(p.group(1)) if p else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default=None)
    ap.add_argument("--threshold", type=float, default=0.3,
                    help="シーン検出のしきい値 (低いほど敏感。0.2〜0.4)")
    ap.add_argument("--cols", type=int, default=6)
    a = ap.parse_args()

    out = a.out or os.path.splitext(a.video)[0] + "_analysis"
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)

    info = probe(a.video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    w, h = (int(v["width"]), int(v["height"])) if v else (0, 0)
    rot = 0
    if v:
        for sd in v.get("side_data_list", []):
            rot = int(sd.get("rotation", 0) or 0)
        if abs(rot) == 90:
            w, h = h, w
    fps = eval(v["avg_frame_rate"]) if v and v["avg_frame_rate"] != "0/0" else 0

    cuts = detect_cuts(a.video, a.threshold) if v else []
    bounds = [0.0] + cuts + [dur]
    shots = [{"index": i, "start": round(bounds[i], 3), "end": round(bounds[i + 1], 3),
              "length": round(bounds[i + 1] - bounds[i], 3)}
             for i in range(len(bounds) - 1)]
    lufs, peak = loudness(a.video) if au else (None, None)

    # 各ショットの中間フレームを書き出し → コンタクトシート
    for s in shots:
        t = (s["start"] + s["end"]) / 2
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", a.video,
             "-frames:v", "1", "-vf", "scale=360:-2",
             os.path.join(out, "frames", f"shot_{s['index']:03d}.jpg")])
    rows = (len(shots) + a.cols - 1) // a.cols
    run(["ffmpeg", "-y", "-v", "error", "-pattern_type", "glob", "-i",
         os.path.join(out, "frames", "shot_*.jpg"), "-vf",
         f"scale=240:-2,pad=iw+8:ih+8:4:4:black,tile={a.cols}x{max(rows,1)}",
         "-frames:v", "1", os.path.join(out, "contact_sheet.jpg")])

    lengths = [s["length"] for s in shots]
    avg = sum(lengths) / len(lengths) if lengths else 0
    result = {
        "file": a.video, "duration": round(dur, 3), "width": w, "height": h,
        "aspect": f"{w}:{h}", "fps": round(fps, 3),
        "video_codec": v and v["codec_name"], "audio_codec": au and au["codec_name"],
        "integrated_lufs": lufs, "true_peak_dbfs": peak,
        "shot_count": len(shots), "avg_shot_length": round(avg, 3),
        "cuts_per_second": round(len(cuts) / dur, 3) if dur else 0,
        "shots": shots,
    }
    with open(os.path.join(out, "cuts.json"), "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    is_vertical = h > w
    lines = [
        f"# 動画分析: {os.path.basename(a.video)}", "",
        "| 項目 | 値 |", "|---|---|",
        f"| 尺 | {dur:.2f} 秒 |",
        f"| 解像度 | {w}x{h} ({'縦型' if is_vertical else '横型/正方形'}) |",
        f"| fps | {fps:.2f} |",
        f"| ショット数 | {len(shots)} |",
        f"| 平均ショット長 | {avg:.2f} 秒 |",
        f"| カット頻度 | {result['cuts_per_second']} 回/秒 |",
        f"| ラウドネス | {lufs} LUFS (peak {peak} dBFS) |", "",
        "## ショット一覧", "", "| # | 開始 | 終了 | 長さ |", "|---|---|---|---|",
    ] + [f"| {s['index']} | {s['start']:.2f} | {s['end']:.2f} | {s['length']:.2f} |"
         for s in shots] + ["", "コンタクトシート: contact_sheet.jpg"]
    with open(os.path.join(out, "report.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:12]))
    print(f"\n→ {out}/ (report.md, cuts.json, contact_sheet.jpg, frames/)")


if __name__ == "__main__":
    main()
