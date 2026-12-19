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
vertical: true で縦書き。"x"(列の中心), "y"(列の上端), "fs"(文字サイズ) を指定。1項目 = 1列 (wrap 0)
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
    # 座布団(背景ボックス)系: BorderStyle=3 では OutlineColour が箱の色
    "pill":     (68, "&H00FFFFFF", "&H00A070F0", "&H00000000", -1, 16, 0, 2, 560),  # 白文字×ピンク箱
    "pillw":    (68, "&H00333333", "&H00FFFFFF", "&H00000000", -1, 16, 0, 2, 560),  # 濃灰文字×白箱
    "label":    (58, "&H00FFFFFF", "&H00000000", "&H80000000", -1, 3, 0, 2, 560),   # 細縁の小見出し
}
BOX_STYLES = {"box", "pill", "pillw"}
DEFAULT_ANIM = {"telop": "fade", "hook": "pop", "emphasis": "pop", "box": "fade", "small": "fade",
                "pill": "bounce", "pillw": "bounce", "label": "fade"}
POS_ALIGN = {"top": (8, 330), "center": (5, 0), "bottom": (2, 560)}
ANIMS = {
    "none": "",
    "fade": r"{\fad(120,120)}",
    "pop": r"{\fad(60,100)\fscx60\fscy60\t(0,110,\fscx112\fscy112)\t(110,200,\fscx100\fscy100)}",
    # 弾むように出る
    "bounce": r"{\fad(40,100)\fscx0\fscy0\t(0,140,\fscx118\fscy118)\t(140,230,\fscx94\fscy94)\t(230,300,\fscx100\fscy100)}",
    # 縦に開いて出る
    "unfold": r"{\fad(40,100)\fscy0\t(0,180,\fscy100)}",
    # 字間が詰まりながら出る(上品)
    "spread": r"{\fad(150,150)\fsp18\t(0,350,\fsp2)}",
    # 1文字ずつ出る (typewriter は別処理)
    "typewriter": "",
    # 話している単語を順にハイライト / 1語ずつ表示 (words か type_speed を使う。別処理)
    "karaoke": "",
    "wordbyword": "",
}


def ts(sec):
    sec = max(0.0, float(sec))
    cs = int(round(sec * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


BREAK_AFTER = set("はがをにでとものへやかよねー、。！？!?）」』 ")
ACC_OPEN, ACC_CLOSE = "\ue000", "\ue001"  # [[ ]] の内部表現 (文字数に数えない)


def vlen(s):
    return len(s) - s.count(ACC_OPEN) - s.count(ACC_CLOSE)


def _split_line(line, n):
    """n文字を超える行を、行数が最小・各行の長さが均等になるように分割する。
    区切りは助詞や句読点の直後を優先する。"""
    import math
    if vlen(line) <= n:
        return [line]
    k = math.ceil(vlen(line) / n)
    target = len(line) / k
    best, score = None, None
    lo, hi = max(1, int(target) - 3), min(len(line) - 1, int(target) + 3)
    for p in range(lo, hi + 1):
        if vlen(line[:p]) > n or vlen(line[p:]) > n * (k - 1):
            continue
        # 英単語・数字の途中と、強調マーカーの内側では切らない
        if line[p - 1].isascii() and line[p - 1].isalnum() and line[p].isascii() and line[p].isalnum():
            continue
        if line[:p].count(ACC_OPEN) != line[:p].count(ACC_CLOSE):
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
    t = text.replace("{", "｛").replace("}", "｝").replace("\\n", "\n")
    return t.replace("[[", ACC_OPEN).replace("]]", ACC_CLOSE)


def apply_accent(text, style, it):
    """[[語]] を強調色・大きめの文字にする (強調語の色替え・ジャンプ率)。"""
    size = int(float(it.get("fs", STYLES[style][0])))   # 項目の fs があればそれを基準に
    col = ass_color(it.get("accent_color", "#FFE600"))
    big = int(size * float(it.get("accent_scale", 1.35)))
    base = ass_color(it["color"]) if "color" in it else (
        "&HFFFFFF&" if "\\1c&HFFFFFF&" in it.get("tags", "") else STYLES[style][1])
    return (text.replace(ACC_OPEN, "{\\1c%s\\fs%d}" % (col, big))
                .replace(ACC_CLOSE, "{\\1c%s\\fs%d}" % (base, size)))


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


def words_text(it, anim):
    """単語ごとのタイミングで \\kf(カラオケ) / \\ko(1語ずつ表示) を付けた本文を作る。
    it["words"] = [{"text":"新しい","start":1.20}, ...] (start は動画の秒)。
    words が無ければ本文を空白で区切り、type_speed 秒ずつ進める。
    単語の text に "\\n" を入れるとそこで改行。"""
    words = it.get("words")
    if not words:
        parts = clean(it["text"]).replace("\n", " \n ").split()
        step = float(it.get("type_speed", 0.35))
        words, t = [], float(it["start"])
        for w in parts:
            if w == "\n":
                words.append({"text": "\n", "start": t}); continue
            words.append({"text": w, "start": t}); t += step
    st0 = float(it["start"]); end = float(it["end"])
    tag = "kf" if anim == "karaoke" else "ko"
    starts = [float(w["start"]) for w in words]
    out = ("{\\1c%s\\2c%s}" % (ass_color(it.get("highlight", "#FFE600")),
                                   ass_color(it.get("color", "#FFFFFF")))
           if anim == "karaoke" else "{\\2a&HFF&}")
    lead = int(round((starts[0] - st0) * 100))
    if lead > 0:
        out += "{\\k%d}" % lead
    for k, w in enumerate(words):
        nxt = starts[k + 1] if k + 1 < len(words) else min(end, starts[k] + 1.0)
        cs = max(1, int(round((nxt - starts[k]) * 100)))
        txt = clean(w["text"]).replace("\n", "\\N")
        out += ("{\\%s%d}%s" % (tag, cs, txt)) if txt != "\\N" else "\\N"
    return out


def ass_color(hexrgb, alpha=0):
    h = hexrgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}&".upper().replace("&H", "&H", 1)


def circle_path(r):
    """半径 r の円。libass は負の座標を含む図形の基準点がずれるので、(r, r) を中心に描く。"""
    k = 0.5523 * r
    c = lambda v: f"{v + r:.1f}"
    return (f"m {c(0)} {c(-r)} b {c(k)} {c(-r)} {c(r)} {c(-k)} {c(r)} {c(0)} "
            f"b {c(r)} {c(k)} {c(k)} {c(r)} {c(0)} {c(r)} "
            f"b {c(-k)} {c(r)} {c(-r)} {c(k)} {c(-r)} {c(0)} "
            f"b {c(-r)} {c(-k)} {c(-k)} {c(-r)} {c(0)} {c(-r)}")


def ring_event(it):
    """指先やポイントを示す、脈打つ丸。{"type":"ring","start","end","x","y","r":70,"color":"#FFFFFF"}
    x,y は 1080x1920 上の座標。"""
    r = float(it.get("r", 70)); col = ass_color(it.get("color", "#FFFFFF"))
    width = float(it.get("width", 7))
    dur = int((float(it["end"]) - float(it["start"])) * 1000)
    pulse = ""
    period = int(it.get("period", 700))
    for t0 in range(0, max(dur - period, 0) + 1, period):
        pulse += f"\\t({t0},{t0 + period // 2},\\fscx112\\fscy112)\\t({t0 + period // 2},{t0 + period},\\fscx100\\fscy100)"
    tags = (f"{{\\an5\\pos({it['x']},{it['y']})\\1a&HFF&\\3c{col}\\bord{width}\\shad0"
            f"\\blur1.5\\fad(120,150)\\fscx40\\fscy40\\t(0,180,\\fscx100\\fscy100){pulse}\\p1}}")
    return (f"Dialogue: 2,{ts(it['start'])},{ts(it['end'])},telop,,0,0,0,,"
            f"{tags}{circle_path(r)}{{\\p0}}\n")


def progress_event(it):
    """動画の進み具合を示すバー。{"type":"progress","start":0,"end":17.5,"y":1500,"height":10,"color":"#FF8FB8"}
    x と width を指定すると、その範囲だけ左から伸びる線になる (下線・マーカー)。"""
    y = int(it.get("y", 1500)); h = int(it.get("height", 10))
    col = ass_color(it.get("color", "#FFFFFF"))
    # grow: 伸びきるまでの秒数 (省略時は end まで掛けて伸びる＝進行バー)。伸びた後は end まで残る
    dur = int(float(it.get("grow", float(it["end"]) - float(it["start"]))) * 1000)
    x0 = int(it.get("x", it.get("margin", 0)))  # 左端。x と width で任意の位置の下線にも使える
    w = int(it.get("width", 1080 - 2 * x0))
    tags = (f"{{\\an7\\pos({x0},{y})\\1c{col}\\bord0\\shad0\\fscx0"
            f"\\t(0,{dur},\\fscx100)\\p1}}")
    return (f"Dialogue: {int(it.get('layer', 2))},{ts(it['start'])},{ts(it['end'])},telop,,0,0,0,,"
            f"{tags}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}\n")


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
        border_style = 3 if name in BOX_STYLES else 1
        head += (f"Style: {name},{font},{size},{pc},&H000000FF,{oc},{bc},{bold},0,0,0,"
                 f"100,100,2,0,{border_style},{bord},{shad},{align},90,140,{mv},1\n")
    ev = "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    for it in items:
        kind = it.get("type", "text")
        if kind == "ring":
            ev += ring_event(it)
            continue
        if kind == "progress":
            ev += progress_event(it)
            continue
        st = it.get("style", default_style)
        if st not in STYLES:
            sys.exit(f"unknown style: {st} (使えるのは {', '.join(STYLES)})")
        anim = it.get("anim", DEFAULT_ANIM[st])
        tags = ANIMS[anim]
        if "color" in it:  # 文字色を上書き (#RRGGBB)
            tags = "{\\1c%s}" % ass_color(it["color"]) + tags
        if it.get("vertical"):
            # 縦書き: @付きフォント＋90度回転 (libass/HarfBuzz の縦組みで「ー」「？」なども縦向きになる)。
            # x = 列の中心、y = 列の上端 (1080x1920)。実測で列の中心は \pos より 0.54×fs 左に来る
            fs = float(it.get("fs", STYLES[st][0]))
            fn = it.get("font", font)
            tags = "{\\an7\\frz-90\\fn@%s\\fs%g\\pos(%d,%d)}" % (
                fn, fs, round(float(it["x"]) + 0.54 * fs), round(float(it["y"]))) + tags
            margin = 0
        elif "align" in it:  # テンキー配置 1〜9 (1=左下, 3=右下, 7=左上, 9=右上)。x,y で座標指定も可
            al = int(it["align"])
            tags = ("{\\an%d\\pos(%d,%d)}" % (al, it["x"], it["y"]) if "x" in it
                    else "{\\an%d}" % al) + tags
            margin = int(it.get("marginv", 0))
        elif "marginv" in it:  # 下端からの距離(px)で位置を細かく指定 (顔を避けたいとき)
            tags = "{\\an2}" + tags
            margin = int(it["marginv"])
        elif "top" in it:  # 上端からの距離(px)
            tags = "{\\an8}" + tags
            margin = int(it["top"])
        elif "pos" in it:
            al, mv = POS_ALIGN[it["pos"]]
            tags = "{\\an%d}" % al + tags
            margin = mv
        else:
            margin = 0
        if it.get("tags"):  # ASS の上書きタグを直接足す (例: "\\frz-6\\blur2")
            tags += "{%s}" % it["tags"]
        n = it.get("wrap", max(wrap_n - 2, 0) if st in ("hook", "emphasis") else wrap_n)
        text = wrap(clean(it["text"]), n)
        if anim in ("karaoke", "wordbyword"):
            text = words_text(it, anim)
        elif anim == "typewriter":
            dur = float(it.get("type_speed", 0.06))
            cs = max(1, int(dur * 100))
            text = "{\\2a&HFF&}" + "".join(
                ("\\N" if ch == "\n" else "{\\ko%d}%s" % (cs, ch)) for ch in text)
        else:
            text = text.replace("\n", "\\N")
        text = apply_accent(text, st, it)
        ev += f"Dialogue: {int(it.get('layer', 1))},{ts(it['start'])},{ts(it['end'])},{st},,0,0,{margin},,{tags}{text}\n"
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
