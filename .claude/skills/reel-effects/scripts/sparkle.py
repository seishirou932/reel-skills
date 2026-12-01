#!/usr/bin/env python3
"""透過のキラキラ(きらめき)素材を生成する。render.py の "overlays" に指定して重ねる。

usage: python3 sparkle.py -o sparkle.mov [--seconds 3] [--count 22] [--region 0,0,1080,1920]
                          [--color "#FFFFFF"] [--size 46] [--seed 1] [--burst]
  --region : キラキラを出す範囲 (1080x1920 座標 x0,y0,x1,y1)。顔の周りや文字の周りなど
  --burst  : 最初にまとめて弾けるように出す(締めのカットや登場演出向き)
"""
import argparse, subprocess
import numpy as np

W, H = 540, 960  # 半分の解像度で作り、合成時に拡大 (軽くするため)


def star(size, color):
    r = size
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d = np.hypot(x, y) + 1e-6
    rays = np.exp(-(np.abs(x) / (r * 0.045)) ** 2) * np.exp(-(np.abs(y) / r) ** 1.4)
    rays += np.exp(-(np.abs(y) / (r * 0.045)) ** 2) * np.exp(-(np.abs(x) / r) ** 1.4)
    diag = (np.exp(-(np.abs(x - y) / (r * 0.05)) ** 2) + np.exp(-(np.abs(x + y) / (r * 0.05)) ** 2)) \
        * np.exp(-(d / (r * 0.45)) ** 1.5) * 0.5
    core = np.exp(-(d / (r * 0.12)) ** 2) + 0.35 * np.exp(-(d / (r * 0.35)) ** 2)
    a = np.clip(rays + diag + core, 0, 1)
    rgb = np.ones((*a.shape, 3), np.float32) * np.array(color, np.float32)
    rgb = rgb * 0.75 + 0.25  # 中心は白っぽく
    return np.dstack([rgb, a])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--count", type=int, default=22)
    ap.add_argument("--region", default="0,0,1080,1920")
    ap.add_argument("--color", default="#FFFFFF")
    ap.add_argument("--size", type=int, default=46, help="最大サイズ(1080幅基準px)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--burst", action="store_true")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    x0, y0, x1, y1 = [int(v) // 2 for v in a.region.split(",")]
    col = [int(a.color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    n = int(a.seconds * a.fps)
    sprites = {s: star(s, col) for s in range(6, a.size // 2 + 1, 2)}
    sizes = sorted(sprites)
    parts = []
    for _ in range(a.count):
        life = rng.uniform(0.5, 1.1)
        t0 = rng.uniform(0, 0.35) if a.burst else rng.uniform(0, max(a.seconds - life, 0.01))
        parts.append(dict(t0=t0, life=life, x=rng.uniform(x0, x1), y=rng.uniform(y0, y1),
                          s=sizes[int(rng.integers(len(sizes) // 3, len(sizes)))],
                          rot=rng.uniform(0, 1), vy=rng.uniform(-12, -4)))
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
                             "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-", "-c:v", "qtrle",
                             "-pix_fmt", "argb", a.out], stdin=subprocess.PIPE)
    for fi in range(n):
        t = fi / a.fps
        rgb = np.zeros((H, W, 3), np.float32); al = np.zeros((H, W), np.float32)
        for p in parts:
            u = (t - p["t0"]) / p["life"]
            if not 0 <= u <= 1:
                continue
            k = np.sin(np.pi * u) ** 1.5 * (0.85 + 0.15 * np.sin(40 * t + p["rot"] * 6))
            spr = sprites[p["s"]]; r = p["s"]
            cx, cy = int(p["x"]), int(p["y"] + p["vy"] * (t - p["t0"]))
            ax0, ay0 = max(cx - r, 0), max(cy - r, 0)
            ax1, ay1 = min(cx + r + 1, W), min(cy + r + 1, H)
            if ax0 >= ax1 or ay0 >= ay1:
                continue
            sp = spr[ay0 - (cy - r):ay1 - (cy - r), ax0 - (cx - r):ax1 - (cx - r)]
            sa = sp[..., 3] * k
            reg = al[ay0:ay1, ax0:ax1]
            rgb[ay0:ay1, ax0:ax1] = rgb[ay0:ay1, ax0:ax1] * (1 - sa[..., None]) + sp[..., :3] * sa[..., None]
            al[ay0:ay1, ax0:ax1] = reg + sa * (1 - reg)
        # rgb は黒の上に重ねた(=アルファ乗算済み)値なので、ストレートアルファに戻す
        rgb = np.where(al[..., None] > 1e-4, rgb / np.maximum(al[..., None], 1e-4), 0)
        frame = np.dstack([rgb, al])
        proc.stdin.write((np.clip(frame, 0, 1) * 255).astype(np.uint8).tobytes())
    proc.stdin.close(); proc.wait()
    print(f"wrote {a.out} ({a.seconds}s, {a.count} sparkles)")


if __name__ == "__main__":
    main()
