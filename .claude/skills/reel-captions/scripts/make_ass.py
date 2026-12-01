#!/usr/bin/env python3
"""テロップ定義(JSON または SRT)から、縦型リール用の ASS 字幕ファイルを作る。

usage:
  python3 make_ass.py captions.json -o captions.ass [--font "IPAGothic"] [--wrap 12]
  python3 make_ass.py subs.srt      -o captions.ass --style telop

captions.json の形式:
{
  "font": "IPAGothic",            # 省略可
  "wrap": 12,                     # 1行の最大文字数(自動改行)。0で無効
  "items": [
    {"start": 0.0, "end": 2.0, "text": "結論から言います", "style": "hook", "anim": "pop"},
    {"start": 2.0, "end": 4.5, "text": "毎朝5分で\\nできる習慣", "style": "telop"},
    {"start": 4.5, "end": 6.0, "text": "ここが大事", "style": "emphasis", "pos": "center"}
  ]
}
style: telop | hook | emphasis | box | small
pos:   top | center | bottom (省略時は style の既定位置)
marginv: 画面下端からの距離(px, 1920基準)。顔を避けて服の上などに置きたいときに使う
anim:  pop | fade | none      (省略時は style の既定)
"""
import argparse, json, re, sys

W, H = 1080, 1920

# 色は ASS 形式 &HAABBGGRR (AA=00 が不透明)
STYLES = {
    #          size  primary      outline      back         bold bord shad align marginV
    "telop":    (76, "&H00FFFFFF", "&H00000000", "&H80000000", -1, 6, 0, 2, 560),
    "hook":     (96, "&H0000E5FF", "&H00000000", "&H80000000", -1, 9, 3, 8, 330),
    "emphasis": (124, "&H000040FF", "&H00FFFFFF", "&H80000000", -1, 7, 0, 5, 0),
    "box":      (64, "&H00FFFFFF", "&HB0000000", "&HB0000000", -1, 18, 0, 2, 560),
    "small":    (48, "&H00FFFFFF", "&H00000000", "&H80000000", 0, 4, 0, 2, 480),
}
DEFAULT_ANIM = {"telop": "fade", "hook": "pop", "emphasis": "pop", "box": "fade", "small": "fade"}
POS_ALIGN = {"top": (8, 330), "center": (5, 0), "bottom": (2, 560)}
ANIMS = {
    "none": "",
    "fade": r"{\fad(120,120)}",
    "pop": r"{\fad(60,100)\fscx60\fscy60\t(0,110,\fscx112\fscy112)\t(110,200,\fscx100\fscy100)}",
}


def ts(sec):
    sec = max(0.0, float(sec))
    cs = int(round(sec * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


BREAK_AFTER = set("はがをにでとものへやかよねー、。！？!?）」』 ")


def _split_line(line, n):
    """n文字を超える行を、行数が最小・各行の長さが均等になるように分割する。
    区切りは助詞や句読点の直後を優先する。"""
    import math
    if len(line) <= n:
        return [line]
    k = math.ceil(len(line) / n)
    target = len(line) / k
    best, score = None, None
    lo, hi = max(1, int(target) - 3), min(len(line) - 1, int(target) + 3)
    for p in range(lo, hi + 1):
        if p > n or len(line) - p > n * (k - 1):
            continue
        sc = abs(p - target) - (3 if line[p - 1] in BREAK_AFTER else 0)
        if score is None or sc < score:
            best, score = p, sc
    if best is None:
        best = min(n, len(line) - 1)
    return [line[:best].rstrip()] + _split_line(line[best:].lstrip(), n)


def wrap(text, n):
    if n <= 0:
        return text
    out = []
    for line in text.split("\n"):
        out += _split_line(line, n)
    return "\n".join(out)


def clean(text):
    return text.replace("{", "｛").replace("}", "｝").replace("\\n", "\n")


def parse_srt(path):
    items = []
    blocks = re.split(r"\n\s*\n", open(path, encoding="utf-8-sig").read().strip())
    for b in blocks:
        lines = b.strip().splitlines()
        tl = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if tl is None:
            continue
        def t(s):
            hh, mm, rest = s.strip().replace(",", ".").split(":")
            return int(hh) * 3600 + int(mm) * 60 + float(rest)
        a, b2 = lines[tl].split("-->")
        items.append({"start": t(a), "end": t(b2), "text": "\n".join(lines[tl + 1:])})
    return items


def build(items, font, wrap_n, default_style):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
"""
    for name, (size, pc, oc, bc, bold, bord, shad, align, mv) in STYLES.items():
        border_style = 3 if name == "box" else 1
        head += (f"Style: {name},{font},{size},{pc},&H000000FF,{oc},{bc},{bold},0,0,0,"
                 f"100,100,2,0,{border_style},{bord},{shad},{align},90,140,{mv},1\n")
    ev = "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    for it in items:
        st = it.get("style", default_style)
        if st not in STYLES:
            sys.exit(f"unknown style: {st} (使えるのは {', '.join(STYLES)})")
        tags = ANIMS[it.get("anim", DEFAULT_ANIM[st])]
        if "marginv" in it:  # 下端からの距離(px)で位置を細かく指定 (顔を避けたいとき)
            tags = "{\\an2}" + tags
            margin = int(it["marginv"])
        elif "pos" in it:
            al, mv = POS_ALIGN[it["pos"]]
            tags = "{\\an%d}" % al + tags
            margin = mv
        else:
            margin = 0
        n = it.get("wrap", max(wrap_n - 2, 0) if st in ("hook", "emphasis") else wrap_n)
        text = wrap(clean(it["text"]), n).replace("\n", "\\N")
        ev += f"Dialogue: 0,{ts(it['start'])},{ts(it['end'])},{st},,0,0,{margin},,{tags}{text}\n"
    return head + ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="captions.json または .srt")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--font", default=None)
    ap.add_argument("--wrap", type=int, default=None)
    ap.add_argument("--style", default="telop", help="SRT 入力時に使うスタイル")
    a = ap.parse_args()
    if a.src.lower().endswith(".srt"):
        data = {"items": parse_srt(a.src)}
    else:
        data = json.load(open(a.src, encoding="utf-8"))
        if isinstance(data, list):
            data = {"items": data}
    font = a.font or data.get("font", "IPAGothic")
    wrap_n = a.wrap if a.wrap is not None else data.get("wrap", 12)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(build(data["items"], font, wrap_n, a.style))
    print(f"wrote {a.out} ({len(data['items'])} lines)")


if __name__ == "__main__":
    main()
