#!/usr/bin/env python3
"""動画演出用の 1080x1920 の画像(PNG)を作る。reel-edit のプランで
  - 背景として使う → clips[] の src に指定 (duration 秒の静止画クリップ)
  - 映像に重ねる   → overlays[] の src に指定 (透過PNG)

usage:
  python3 graphics.py card   -o card.png  [--colors "#1B0B3B,#5B2BB5"]                     # 章見出し等の背景(不透明)
  python3 graphics.py steps  -o steps.png --title "AIに任せる3つの作業" --items "カット,テロップ,BGM" [--upto 2] [--active 2]
  python3 graphics.py flow   -o flow.png  --title "AI編集の流れ" --items "撮った素材,AIで編集,完成" [--upto 2]
  python3 graphics.py tape   -o tape.png  [--text "CAUTION 注意"]                            # 上下の警告テープ(透過)
  python3 graphics.py stage  -o stage.png --title "受講生の成果" --photos a.jpg,b.jpg,c.jpg [--labels "A,B,C"] [--upto 2]
  python3 graphics.py bar    -o bar.png   [--y 1300] [--height 150] [--color "#5B2BB5"]      # 横いっぱいの帯(透過)

--upto k: 先頭 k 個だけ描く (1つずつ出す演出は k=1,2,3… の画像を作って overlays を順に重ねる)
--active k: k 番目を強調色にする (今の手順を目立たせる)
色は "#RRGGBB"。文字は IPAGothic (--font で .ttf/.otf のパスを指定可)。
"""
import argparse, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT = 250, 420, 140  # アプリのUIに隠れる範囲


def font_path(name="IPAGothic"):
    try:
        return subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True,
                              text=True).stdout.strip()
    except FileNotFoundError:
        return "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"


def rgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def gradient(c1, c2, size=(W, H)):
    a, b = rgb(c1), rgb(c2)
    im = Image.new("RGBA", size)
    d = ImageDraw.Draw(im)
    for y in range(size[1]):
        t = y / (size[1] - 1)
        d.line([(0, y), (size[0], y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    return im


def text_c(d, xy, s, f, fill, stroke=0, stroke_fill=None):
    d.text(xy, s, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=stroke_fill)


def panel(im, box, fill, radius=36, shadow=True):
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([box[0] + 8, box[1] + 12, box[2] + 8, box[3] + 12], radius, fill=(0, 0, 0, 110))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    ImageDraw.Draw(im).rounded_rectangle(box, radius, fill=fill)


def card(a, F):
    c1, c2 = (a.colors or "#1B0B3B,#5B2BB5").split(",")
    im = gradient(c1, c2)
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([140, 560, 940, 1360], fill=(255, 255, 255, 50))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    return im


def steps(a, F):
    items = a.items.split(",")
    n = len(items)
    upto = a.upto or n
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    top, row = 420, 150
    box = [80, top, W - SAFE_RIGHT - 20, top + 150 + row * n + 40]
    panel(im, box, rgb(a.panel or "#1E1440", 235))
    d = ImageDraw.Draw(im)
    if a.title:
        text_c(d, ((box[0] + box[2]) // 2, top + 75), a.title, F(56), rgb("#FFFFFF"))
    for k, s in enumerate(items[:upto], 1):
        y = top + 150 + row * (k - 1) + row // 2
        act = a.active == k
        accent = rgb(a.accent or "#FF4FA0") if act else rgb("#7B5CFF")
        d.rounded_rectangle([box[0] + 30, y - 55, box[2] - 30, y + 55], 24,
                            fill=rgb("#FFFFFF", 255 if act else 225))
        d.ellipse([box[0] + 50, y - 40, box[0] + 130, y + 40], fill=accent)
        text_c(d, (box[0] + 90, y), str(k), F(48), rgb("#FFFFFF"))
        d.text((box[0] + 160, y), s, font=F(54), fill=rgb("#1E1440"), anchor="lm")
    return im


def flow(a, F):
    items = a.items.split(",")
    n = len(items)
    upto = a.upto or n
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = 420
    if a.title:
        panel(im, [240, top, 840 - 40, top + 90], rgb(a.panel or "#1E1440", 235), 45, False)
        d = ImageDraw.Draw(im)
        text_c(d, (520, top + 45), a.title, F(44), rgb("#FFFFFF"))
        top += 140
    gap = min(260, (H - SAFE_BOTTOM - top - 40) // max(n, 1))
    bw, bh = 560, int(gap * 0.55)
    cx = (W - SAFE_RIGHT) // 2 + 30
    for k, s in enumerate(items[:upto]):
        y = top + gap * k
        panel(im, [cx - bw // 2, y, cx + bw // 2, y + bh], rgb("#FFFFFF", 240), 28)
        d = ImageDraw.Draw(im)
        text_c(d, (cx, y + bh // 2), s, F(50), rgb("#1E1440"))
        if k + 1 < upto:  # 次の箱への矢印
            ay0, ay1 = y + bh + 12, y + gap - 12
            col = rgb(a.accent or "#FFD43B")
            d.rectangle([cx - 9, ay0, cx + 9, ay1 - 30], fill=col)
            d.polygon([(cx - 34, ay1 - 34), (cx + 34, ay1 - 34), (cx, ay1)], fill=col)
    return im


def tape(a, F):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    th = 110
    stripe = Image.new("RGBA", (W + 400, th), rgb("#FFD400"))
    sd = ImageDraw.Draw(stripe)
    for x in range(-th, W + 400, 90):
        sd.polygon([(x, th), (x + 45, th), (x + 45 + th, 0), (x + th, 0)], fill=rgb("#111111"))
    label = a.text or "CAUTION 注意"
    for y, ang in ((SAFE_TOP + 40, 4), (H - SAFE_BOTTOM - 40 - th, -4)):
        band = stripe.copy()
        bd = ImageDraw.Draw(band)
        lw = bd.textlength(label, font=F(54)) + 60
        bx = (W + 400 - lw) / 2
        bd.rectangle([bx, 12, bx + lw, th - 12], fill=rgb("#FFD400"))
        bd.text(((W + 400) / 2, th / 2), label, font=F(54), fill=rgb("#111111"), anchor="mm")
        band = band.rotate(ang, expand=True, resample=Image.BICUBIC)
        im.alpha_composite(band, (int(-200 - (band.width - W - 400) / 2), int(y - (band.height - th) / 2)))
    return im


def stage(a, F):
    photos = a.photos.split(",")
    labels = (a.labels or "").split(",") if a.labels else []
    upto = a.upto or len(photos)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    n = len(photos)
    fw = (W - 120 - 40 * (n + 1)) // n
    fh = int(fw * 16 / 9) if n >= 3 else int(fw * 1.2)
    fh = min(fh, 760)
    y0 = 560
    panel(im, [60, 380, W - 60, y0 + fh + (130 if labels else 60)], rgb(a.panel or "#2A0F5C", 235), 30)
    d = ImageDraw.Draw(im)
    if a.title:
        d.rounded_rectangle([300, 410, 780, 490], 40, fill=rgb(a.accent or "#FF4FA0"))
        text_c(d, (540, 450), a.title, F(44), rgb("#FFFFFF"))
    for k, p in enumerate(photos[:upto]):
        x0 = 60 + 40 + k * (fw + 40)
        ph = Image.open(p).convert("RGBA")
        s = max(fw / ph.width, fh / ph.height)
        ph = ph.resize((int(ph.width * s) + 1, int(ph.height * s) + 1))
        ph = ph.crop(((ph.width - fw) // 2, (ph.height - fh) // 2, (ph.width - fw) // 2 + fw, (ph.height - fh) // 2 + fh))
        d.rounded_rectangle([x0 - 8, y0 - 8, x0 + fw + 8, y0 + fh + 8], 18, fill=rgb("#FFFFFF"))
        im.alpha_composite(ph, (x0, y0))
        if k < len(labels) and labels[k]:
            text_c(d, (x0 + fw // 2, y0 + fh + 60), labels[k], F(40), rgb("#FFFFFF"))
    return im


def bar(a, F):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y, h = a.y or 1300, a.height or 150
    c = rgb(a.color or "#5B2BB5", 235)
    band = gradient("#%02X%02X%02X" % c[:3], "#%02X%02X%02X" % tuple(max(0, v - 60) for v in c[:3]), (W, h))
    band.putalpha(c[3])
    im.alpha_composite(band, (0, y - h // 2))
    d = ImageDraw.Draw(im)
    d.rectangle([0, y - h // 2, W, y - h // 2 + 6], fill=rgb("#FFD43B"))
    d.rectangle([0, y + h // 2 - 6, W, y + h // 2], fill=rgb("#FFD43B"))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["card", "steps", "flow", "tape", "stage", "bar"])
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--title"); ap.add_argument("--items"); ap.add_argument("--text")
    ap.add_argument("--photos"); ap.add_argument("--labels")
    ap.add_argument("--upto", type=int); ap.add_argument("--active", type=int)
    ap.add_argument("--colors"); ap.add_argument("--panel"); ap.add_argument("--accent")
    ap.add_argument("--color"); ap.add_argument("--y", type=int); ap.add_argument("--height", type=int)
    ap.add_argument("--font", default=None)
    a = ap.parse_args()
    fp = a.font or font_path()
    F = lambda size: ImageFont.truetype(fp, size)
    im = globals()[a.kind](a, F)
    im.save(a.out)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
