#!/usr/bin/env python3
"""テロップ定義(captions.json)が「必ず守るルール」に沿っているか機械的に点検する。

usage: python3 check_captions.py captions.json [--max-chars 16] [--cps 4] [--min-sec 1.0]
  ERROR (必ず直す): 1行の文字数(04)・最大2行(06)・表示時間 1秒4文字(07)・最低1秒(22)
                    行頭禁則(11)・全角数字(16)・英単語の分断(21)
  WARN  (確認する): 句読点の残り(14)・助詞で始まる行(20)・フィラーの残り(08)
終了コード: ERROR があれば 1。
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "reel-captions", "scripts"))
from make_ass import wrap, clean, vlen, ACC_OPEN, ACC_CLOSE  # noqa: E402

HEAD_NG = set("、。，．,.！？!?）)」』】ー〜ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ・：;:")
PARTICLES = ("を", "が", "は", "に", "へ", "で", "も", "の", "と", "や")
FILLERS = ("えー", "えっと", "あのー", "あの、", "まあ", "なんか", "そのー", "うーん")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("captions")
    ap.add_argument("--max-chars", type=int, default=16)
    ap.add_argument("--cps", type=float, default=4.0, help="1秒あたりに読める文字数")
    ap.add_argument("--min-sec", type=float, default=1.0)
    a = ap.parse_args()
    data = json.load(open(a.captions, encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    wrap_n = data.get("wrap", 12) if isinstance(data, dict) else 12
    errors = warns = 0

    def report(level, i, rule, msg, text):
        nonlocal errors, warns
        if level == "ERROR":
            errors += 1
        else:
            warns += 1
        print(f"[{level}] #{i:03d} ルール{rule}: {msg}  「{text}」")

    for i, it in enumerate(items):
        if it.get("type", "text") != "text":
            continue
        raw = it["text"].replace("\\n", "\n")
        st = it.get("style", "telop")
        n = it.get("wrap", max(wrap_n - 2, 0) if st in ("hook", "emphasis") else wrap_n)
        lines = wrap(clean(raw), n).split("\n") if n else clean(raw).split("\n")
        plain = [l.replace(ACC_OPEN, "").replace(ACC_CLOSE, "") for l in lines]
        show = " / ".join(plain)
        chars = sum(vlen(l) for l in lines)
        dur = float(it["end"]) - float(it["start"])
        if any(len(l) > a.max_chars for l in plain):
            report("ERROR", i, "04", f"1行{a.max_chars}文字を超える行がある", show)
        if len(plain) > 2:
            report("ERROR", i, "06", f"{len(plain)}行ある (最大2行)", show)
        if dur < a.min_sec - 1e-6:
            report("ERROR", i, "22", f"表示 {dur:.2f}秒 (最低{a.min_sec}秒)", show)
        if chars / a.cps > dur + 1e-6:
            report("ERROR", i, "07", f"{chars}文字に {dur:.2f}秒 (必要 {chars / a.cps:.2f}秒)", show)
        for l in plain[1:]:
            if l and l[0] in HEAD_NG:
                report("ERROR", i, "11", f"行頭に「{l[0]}」", show)
        for k in range(len(plain) - 1):
            x, y = plain[k], plain[k + 1]
            # 元の文で空白なしに続いていた所で切れている場合だけ (単語間の空白で切るのは正しい)
            flat = raw.replace("\n", " ").replace("[[", "").replace("]]", "")  # 手で入れた改行は単語の区切り扱い
            if (x and y and x[-1].isascii() and x[-1].isalnum() and y[0].isascii() and y[0].isalnum()
                    and (x[-8:] + y[:8]) in flat):
                report("ERROR", i, "21", "英単語・数字が行をまたいで分断されている", show)
        if re.search(r"[０-９]", raw):
            report("ERROR", i, "16", "全角数字がある (半角の算用数字に)", show)
        if re.search(r"[、。]", raw) and st not in ("small",):
            report("WARN", i, "14", "句読点が残っている (スペースで区切るか消す)", show)
        for l in plain[1:]:
            if l.startswith(PARTICLES):
                report("WARN", i, "20", "行頭が助詞の可能性", show)
        if any(f in raw for f in FILLERS):
            report("WARN", i, "08", "フィラーが残っている可能性", show)
    print(f"\n{len(items)}項目を点検: ERROR {errors} / WARN {warns}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
