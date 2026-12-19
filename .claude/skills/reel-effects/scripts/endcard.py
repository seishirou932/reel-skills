#!/usr/bin/env python3
"""リールのエンドカード(予約・登録の案内)画像を作る。参考リールによくある
「THANK YOU FOR WATCHING ＋ 案内の枠 ＋ スマホ画面でリンクを強調」の型。

usage: python3 endcard.py -o endcard.png --logo logo.jpg --name "SALON NAME" \
        --line1 "ご予約・ご登録：プロフィールのリンクをタップ" --line2 "お問い合わせ：メッセージより" \
        [--link-label "プロフィールのリンク"] [--json endcard.json]
--json には、リンクとメッセージボタンの位置(1080x1920座標)を書き出す。reel-captions の ring で強調するのに使う。
※ 実在のSNS画面を模したものではなく、ロゴとボタンだけの簡単なイラスト。数字やアカウント名は描かない。
"""
import argparse, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Medium.ttc"
SERIF_B = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"


def font(path, size):
    for idx in range(0, 10):  # TTC の中から日本語(JP)のフェイスを選ぶ
        f = ImageFont.truetype(path, size, index=idx)
        if "JP" in " ".join(f.getname()):
            return f
    return ImageFont.truetype(path, size)


def center_text(d, y, text, f, fill, spacing=0):
    if spacing:
        widths = [d.textlength(ch, font=f) for ch in text]
        total = sum(widths) + spacing * (len(text) - 1)
        x = (W - total) / 2
        for ch, w in zip(text, widths):
            d.text((x, y), ch, font=f, fill=fill); x += w + spacing
    else:
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=fill)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--logo", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--line1", required=True)
    ap.add_argument("--line2", default="")
    ap.add_argument("--link-label", default="プロフィールのリンク")
    ap.add_argument("--accent", default="#B4546E", help="案内の文字と強調枠の色")
    ap.add_argument("--json", default=None)
    ap.add_argument("--logo-crop", default=None, help="ロゴ画像の切り抜き範囲 x0,y0,x1,y1 (エンブレム部分だけを丸く使う)")
    a = ap.parse_args()

    # 背景: 淡いクリーム→ピンクのグラデーション
    bg = Image.new("RGB", (W, H))
    top, bot = (246, 241, 232), (245, 228, 231)
    for y in range(H):
        k = y / H
        bg.paste(tuple(int(top[i] * (1 - k) + bot[i] * k) for i in range(3)), (0, y, W, y + 1))
    d = ImageDraw.Draw(bg)
    center_text(d, 250, "THANK YOU FOR WATCHING", font(SERIF, 46), (110, 104, 98), spacing=6)

    # 案内の枠
    f1 = font(SERIF_B, 40)
    lines = [l for l in (a.line1, a.line2) if l]
    box_w = max(d.textlength(l, font=f1) for l in lines) + 90
    bx0, by0 = (W - box_w) / 2, 350
    by1 = by0 + 40 + 66 * len(lines)
    d.rectangle([bx0, by0, bx0 + box_w, by1], outline=(201, 162, 122), width=3, fill=(255, 255, 255))
    for i, l in enumerate(lines):
        center_text(d, by0 + 24 + 66 * i, l, f1, a.accent)

    # スマホの枠と画面
    px0, py0, px1, py1 = 210, 600, 870, 1900
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([px0 + 10, py0 + 20, px1 + 10, py1 + 20], 80, fill=120)
    bg.paste((60, 50, 50), (0, 0), shadow.filter(ImageFilter.GaussianBlur(25)))
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([px0, py0, px1, py1], 80, fill=(250, 250, 250), outline=(40, 40, 44), width=18)
    d.rounded_rectangle([(px0 + px1) / 2 - 90, py0 + 30, (px0 + px1) / 2 + 90, py0 + 62], 16, fill=(40, 40, 44))

    # ロゴ(円形) と店名
    logo = Image.open(a.logo).convert("RGB")
    if a.logo_crop:
        logo = logo.crop(tuple(int(v) for v in a.logo_crop.split(",")))
    else:
        s = min(logo.size); lx, ly = (logo.width - s) // 2, (logo.height - s) // 2
        logo = logo.crop((lx, ly, lx + s, ly + s))
    logo = logo.resize((230, 230))
    mask = Image.new("L", (230, 230), 0); ImageDraw.Draw(mask).ellipse([0, 0, 229, 229], fill=255)
    cx = (px0 + px1) // 2
    bg.paste(logo, (cx - 115, py0 + 120), mask)
    center_text(d, py0 + 380, a.name, font(SERIF_B, 64), (60, 52, 44), spacing=10)

    # リンク(強調枠) とボタン
    fl = font(SANS, 38)
    lw = d.textlength(a.link_label, font=fl) + 80
    link = [cx - lw / 2, py0 + 500, cx + lw / 2, py0 + 576]
    d.rounded_rectangle(link, 18, fill=(255, 255, 255), outline=a.accent, width=6)
    center_text(d, py0 + 512, a.link_label, fl, (40, 90, 160))
    fb = font(SANS, 36)
    b1 = [px0 + 70, py0 + 630, cx - 15, py0 + 700]
    b2 = [cx + 15, py0 + 630, px1 - 70, py0 + 700]
    d.rounded_rectangle(b1, 14, fill=(60, 110, 230))
    d.rounded_rectangle(b2, 14, fill=(255, 255, 255), outline=a.accent, width=6)
    for (x0, y0, x1, y1), t, col in ((b1, "フォロー", (255, 255, 255)), (b2, "メッセージ", (40, 40, 44))):
        w = d.textlength(t, font=fb); d.text(((x0 + x1 - w) / 2, y0 + 12), t, font=fb, fill=col)
    # 画面下の飾り(投稿のサムネイル風の淡い四角)
    for r in range(2):
        for c in range(3):
            x = px0 + 40 + c * 197; y = py0 + 760 + r * 200
            d.rounded_rectangle([x, y, x + 185, y + 185], 10, fill=(236, 230, 222))
    bg.save(a.out, quality=95)
    if a.json:
        json.dump({"link": [round(v) for v in link], "message": [round(v) for v in b2]}, open(a.json, "w"))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
