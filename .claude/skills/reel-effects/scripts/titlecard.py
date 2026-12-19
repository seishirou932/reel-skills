#!/usr/bin/env python3
"""ロゴ風の文字タイトル(大きな見出し＋小さな副題)を、背景透過の素材として作る。
render.py の "overlays" に指定して重ねる。テロップ(読む文字)ではなくロゴ扱いの文字に使う。

usage: python3 titlecard.py -o title.mov --title "SALON NAME" --sub "PREVENTION・BEAUTY・WELLNESS" \
        [--seconds 2.1] [--y 960] [--box] [--title-size 150] [--sub-size 46]
  --box   : 白い半透明の箱に入れる(参考リールの場所テロップ風)。省略時は白文字＋影
"""
import argparse, subprocess, tempfile, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
SERIF_B = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SERIF_M = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Medium.ttc"


def font(path, size):
    for idx in range(10):
        f = ImageFont.truetype(path, size, index=idx)
        if "JP" in " ".join(f.getname()):
            return f
    return ImageFont.truetype(path, size)


def spaced_width(d, text, f, sp):
    return sum(d.textlength(c, font=f) for c in text) + sp * (len(text) - 1)


def draw_spaced(d, x, y, text, f, fill, sp):
    for c in text:
        d.text((x, y), c, font=f, fill=fill); x += d.textlength(c, font=f) + sp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--sub", default="")
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--y", type=int, default=960, help="中心の高さ")
    ap.add_argument("--title-size", type=int, default=150)
    ap.add_argument("--sub-size", type=int, default=46)
    ap.add_argument("--box", action="store_true")
    ap.add_argument("--shadow", type=int, default=160, help="枠なしのときの影の濃さ 0〜255 (白い背景の上では 210 前後)")
    ap.add_argument("--blur", type=int, default=8, help="影のぼかし半径")
    a = ap.parse_args()
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    ft, fsb = font(SERIF_B, a.title_size), font(SERIF_M, a.sub_size)
    sp_t, sp_s = a.title_size * 0.12, a.sub_size * 0.12
    tw = spaced_width(d, a.title, ft, sp_t); sw = spaced_width(d, a.sub, fsb, sp_s) if a.sub else 0
    th = a.title_size * 1.05; gap = a.sub_size * 0.6; sh = a.sub_size * 1.2 if a.sub else 0
    block_h = th + (gap + sh if a.sub else 0)
    top = a.y - block_h / 2
    ink = (17, 17, 17, 255) if a.box else (255, 255, 255, 255)
    if a.box:
        bw = max(tw, sw) + 120
        d.rectangle([(W - bw) / 2, top - 50, (W + bw) / 2, top + block_h + 40], fill=(255, 255, 255, 235))
    else:  # 白文字の下にやわらかい影
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(shadow)
        draw_spaced(sd, (W - tw) / 2 + 4, top + 6 - a.title_size * 0.2, a.title, ft, (0, 0, 0, a.shadow), sp_t)
        if a.sub:
            draw_spaced(sd, (W - sw) / 2 + 3, top + th + gap + 4, a.sub, fsb, (0, 0, 0, a.shadow), sp_s)
        img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(a.blur))); d = ImageDraw.Draw(img)
    draw_spaced(d, (W - tw) / 2, top - a.title_size * 0.2, a.title, ft, ink, sp_t)
    if a.sub:
        draw_spaced(d, (W - sw) / 2, top + th + gap, a.sub, fsb, ink, sp_s)
    with tempfile.TemporaryDirectory() as td:
        png = os.path.join(td, "t.png"); img.save(png)
        if a.out.lower().endswith(".png"):
            img.save(a.out)
        else:
            fo = min(0.25, a.seconds / 4)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "30", "-i", png,
                            "-t", f"{a.seconds}", "-vf",
                            f"format=rgba,fade=t=in:st=0:d={fo}:alpha=1,fade=t=out:st={a.seconds - fo}:d={fo}:alpha=1",
                            "-c:v", "qtrle", "-pix_fmt", "argb", a.out], check=True)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
