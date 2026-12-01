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
anim:  pop | bounce | unfold | spread | typewriter | karaoke | words | fade | none (省略時は style の既定)
       karaoke=話している単語が hl 色(既定 #FFE500)に変わる / words=1語ずつ出る
       どちらも "words": [{"w","start","end"}] (transcribe.py --words の出力) があれば単語の時刻に合わせる
追加キー(凝ったテロップ用。詳しくは reel-telop スキル):
  color "#RRGGBB" 文字色 / size 文字サイズpx / font フォント名 / tags ASS上書きタグ文字列
  pos_xy [x, y] 座標指定(an で基準点、既定5=中心) / layer 重なり順(既定1)
  raw true 本文中の {\\タグ} を有効にする(自動改行なし、改行は \\N)
  move {"from":[x,y],"dur":0.3,"ease":"out|in|inout|back|bounce|linear","fade":true} イージング付きで pos_xy へ登場
  move_out {"to":[x,y],"dur":0.3,"ease":"in","fade":true} 退場 (move 系の項目では anim は使わない)
type: "ring"(脈打つ丸) / "progress"(進行バー) は図形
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
    # 話している単語の色が順に変わる / 1語ずつ出る (words があれば単語の時刻、なければ均等割り)
    "karaoke": r"{\fad(60,100)}",
    "words": r"{\fad(0,100)}",
}


def timed_words(it, text):
    """karaoke / words 用に、改行済みの text に {\\kf}/{\\ko} を差し込む。"""
    start, end = float(it["start"]), float(it["end"])
    words = it.get("words")
    if not words:  # 単語の時刻がないときは1文字ずつ、表示時間の85%で読み終わる均等割り
        chars = [c for c in text if c != "\n"]
        step = (end - start) * 0.85 / max(len(chars), 1)
        words = [{"w": c, "start": start + k * step, "end": start + (k + 1) * step}
                 for k, c in enumerate(chars)]
    tag = "kf" if it.get("anim") == "karaoke" else "ko"
    words = [w for w in words if clean(w["w"]).strip()]
    if not words:
        return text.replace("\n", "\\N")
    # \\k 系は前から順に進むので、各単語の長さ = 次の単語の頭までの時間
    lead = int(round((float(words[0]["start"]) - start) * 100))
    out, idx = ("{\\%s%d}" % (tag, lead) if lead > 0 else ""), 0
    for k, w in enumerate(words):
        nxt = float(words[k + 1]["start"]) if k + 1 < len(words) else float(w["end"])
        cs = max(1, int(round((nxt - float(w["start"])) * 100)))
        out += "{\\%s%d}" % (tag, cs)
        for ch in clean(w["w"]).strip():
            while idx < len(text) and text[idx] != ch:
                if text[idx] == "\n":
                    out += "\\N"
                idx += 1
            out += ch
            idx += 1
    return out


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
    """動画の進み具合を示すバー。{"type":"progress","start":0,"end":17.5,"y":1500,"height":10,"color":"#FF8FB8"}"""
    y = int(it.get("y", 1500)); h = int(it.get("height", 10))
    col = ass_color(it.get("color", "#FFFFFF"))
    dur = int((float(it["end"]) - float(it["start"])) * 1000)
    x0 = int(it.get("margin", 0)); w = 1080 - 2 * x0
    tags = (f"{{\\an7\\pos({x0},{y})\\1c{col}\\bord0\\shad0\\fscx0"
            f"\\t(0,{dur},\\fscx100)\\p1}}")
    return (f"Dialogue: 2,{ts(it['start'])},{ts(it['end'])},telop,,0,0,0,,"
            f"{tags}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}\n")


EASE = {
    "linear": lambda p: p,
    "out": lambda p: 1 - (1 - p) ** 3,             # イーズアウト: 速く出て、ゆっくり止まる
    "in": lambda p: p ** 3,                        # イーズイン: ゆっくり動き出して速く去る
    "inout": lambda p: 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2,
    "back": lambda p: 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2,  # 少し行き過ぎて戻る
    "bounce": lambda p: _bounce(p),               # 着地して弾む
}


def _bounce(p):
    n, d = 7.5625, 2.75
    if p < 1 / d:
        return n * p * p
    if p < 2 / d:
        p -= 1.5 / d; return n * p * p + 0.75
    if p < 2.5 / d:
        p -= 2.25 / d; return n * p * p + 0.9375
    p -= 2.625 / d; return n * p * p + 0.984375


def move_events(it, style, tags, text, layer, fps=30):
    """イージング付きの移動。ASS の \\move は等速なので、1フレームずつ位置を変えた行を並べる。
    "move": {"from":[x,y], "dur":0.3, "ease":"out", "fade":true}   … 登場
    "move_out": {"to":[x,y], "dur":0.3, "ease":"in", "fade":true}  … 退場
    到着位置は pos_xy (an で基準点)。"""
    st, en = float(it["start"]), float(it["end"])
    x1, y1 = map(float, it["pos_xy"])
    an = int(it.get("an", 5))
    lines = []

    def line(a, b, x, y, alpha=None):
        al = "\\alpha&H%02X&" % int(alpha) if alpha is not None else ""
        lines.append(f"Dialogue: {layer},{ts(a)},{ts(b)},{style},,0,0,0,,"
                     f"{{\\an{an}\\pos({x:.1f},{y:.1f}){al}}}{tags}{text}\n")

    t_in, t_out = st, en
    mi = it.get("move")
    if mi:
        x0, y0 = map(float, mi.get("from", [x1, y1]))
        n = max(1, int(round(float(mi.get("dur", 0.3)) * fps)))
        f = EASE[mi.get("ease", "out")]
        for k in range(n):
            q = f((k + 1) / n) if k + 1 < n else 1.0
            line(st + k / fps, st + (k + 1) / fps, x0 + (x1 - x0) * q, y0 + (y1 - y0) * q,
                 255 * (1 - min((k + 1) / n, 1)) if mi.get("fade") else None)
        t_in = st + n / fps
    mo = it.get("move_out")
    if mo:
        n = max(1, int(round(float(mo.get("dur", 0.3)) * fps)))
        t_out = en - n / fps
    line(t_in, t_out, x1, y1)
    if mo:
        x2, y2 = map(float, mo.get("to", [x1, y1]))
        f = EASE[mo.get("ease", "in")]
        for k in range(n):
            q = f((k + 1) / n)
            line(t_out + k / fps, t_out + (k + 1) / fps, x1 + (x2 - x1) * q, y1 + (y2 - y1) * q,
                 255 * (k + 1) / n if mo.get("fade") else None)
    return "".join(lines)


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
        extra = ""
        if "size" in it:  # 文字サイズを上書き (px, 1920基準)。ジャンプ率を付けたいとき
            extra += "\\fs%d" % int(it["size"])
        if "font" in it:  # この項目だけフォントを変える (fc-list :lang=ja で名前を確認)
            extra += "\\fn%s" % it["font"]
        if "tags" in it:  # ASS の上書きタグをそのまま足す (例 "\\blur4\\3c&HFF00FF&")
            extra += it["tags"]
        if extra:
            tags = tags + "{%s}" % extra
        if "move" in it or "move_out" in it:  # イージング付き移動 (pos_xy が到着位置)
            look = ("{\\1c%s}" % ass_color(it["color"]) if "color" in it else "") + \
                   ("{%s}" % extra if extra else "")
            body = it["text"].replace("\n", "\\N") if it.get("raw") else \
                wrap(clean(it["text"]), it.get("wrap", wrap_n)).replace("\n", "\\N")
            ev += move_events(it, st, look, body, int(it.get("layer", 1)))
            continue
        if "pos_xy" in it:  # 1080x1920 上の座標 [x, y] に中心を置く
            x, y = it["pos_xy"]
            tags = "{\\an%d\\pos(%s,%s)}" % (int(it.get("an", 5)), x, y) + tags
            margin = 0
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
        n = it.get("wrap", max(wrap_n - 2, 0) if st in ("hook", "emphasis") else wrap_n)
        if it.get("raw"):  # 本文中の {\\タグ} を有効にする。自動改行はしないので \\N で改行
            text = it["text"].replace("\n", "\\N")
        else:
            text = wrap(clean(it["text"]), n)
        if it.get("raw"):
            pass
        elif anim in ("karaoke", "words"):
            hl = ass_color(it.get("hl", "#FFE500"))
            pre = ("{\\2c&H00FFFFFF&\\1c%s}" % hl) if anim == "karaoke" else "{\\2a&HFF&}"
            text = pre + timed_words(it, text)
        elif anim == "typewriter":
            dur = float(it.get("type_speed", 0.06))
            cs = max(1, int(dur * 100))
            text = "{\\2a&HFF&}" + "".join(
                ("\\N" if ch == "\n" else "{\\ko%d}%s" % (cs, ch)) for ch in text)
        else:
            text = text.replace("\n", "\\N")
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
