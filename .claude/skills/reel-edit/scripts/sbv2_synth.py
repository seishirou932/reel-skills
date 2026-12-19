#!/usr/bin/env python3
"""Style-Bert-VITS2 (JP-Extra) でまとめて読み上げる。tts.py の provider "sbv2" から呼ばれる。

専用の Python 3.11 環境で動かす（tts.py --setup-sbv2 が作る）:
  ~/.cache/reel-tts/sbv2-venv/bin/python sbv2_synth.py jobs.json

jobs.json:
{"model": "jvnv-F2-jp", "jobs": [{"text": "...", "out": "/path/a.wav",
  "style": "Neutral", "style_weight": 1.0, "sdp_ratio": 0.4, "noise": 0.6, "noise_w": 0.8,
  "length": 1.0, "pitch_scale": 1.0, "intonation_scale": 1.0,
  "assist_text": "落ち着いて、やさしく語りかけるように。", "assist_text_weight": 0.7,
  "accent": {"ご予約": "LHHH", "以上": "HLL"}}]}

accent: 文中の語のアクセントをモーラごとに L(低)/H(高) で上書きする。pyopenjtalk の
推定が不自然な語（「ご予約」が ごよ\やく になる、複合語で核がずれる 等）を直す。
同じ語が複数あるときは最初の1つ。"""
import glob
import json
import os
import sys
import wave

import numpy as np

VOWELS = {"a", "i", "u", "e", "o", "N", "q"}


def accent_tones(text, accent):
    """accent {"語": "LHH..."} を反映した tone 列を返す（音素は g2p のまま）。"""
    from style_bert_vits2.nlp.japanese.g2p import g2p
    from style_bert_vits2.nlp.japanese.normalizer import normalize_text
    nt = normalize_text(text)
    phones, tones, w2p = g2p(nt, use_jp_extra=True, raise_yomi_error=False)
    tones = list(tones)
    for word, pat in accent.items():
        w = normalize_text(word)
        i = nt.find(w)
        if i < 0:
            print(f"warn: accent target {word} not in text", file=sys.stderr)
            continue
        a = sum(w2p[:i + 1])                     # w2p[0] は先頭の "_"
        b = a + sum(w2p[i + 1:i + 1 + len(w)])
        morae, cur = [], []
        for k in range(a, b):                    # 子音は次の母音と同じモーラ
            cur.append(k)
            if phones[k] in VOWELS:
                morae.append(cur)
                cur = []
        if cur:
            morae.append(cur)
        if len(morae) != len(pat):
            print(f"warn: {word} has {len(morae)} morae "
                  f"({''.join(phones[a:b])}), pattern {pat}", file=sys.stderr)
        for m, c in zip(morae, pat):
            for k in m:
                tones[k] = 1 if c.upper() == "H" else 0
    return tones


ROOT = os.path.join(os.path.expanduser("~"), ".cache", "reel-tts", "sbv2")


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    from style_bert_vits2.constants import Languages
    from style_bert_vits2.nlp import bert_models
    from style_bert_vits2.tts_model import TTSModel

    bert = os.path.join(ROOT, "bert")
    bert_models.load_model(Languages.JP, bert)
    bert_models.load_tokenizer(Languages.JP, bert)
    mdir = os.path.join(ROOT, "models", cfg["model"])
    model = TTSModel(model_path=glob.glob(os.path.join(mdir, "*.safetensors"))[0],
                     config_path=os.path.join(mdir, "config.json"),
                     style_vec_path=os.path.join(mdir, "style_vectors.npy"), device="cpu")
    keys = ("style", "style_weight", "sdp_ratio", "noise", "noise_w", "length",
            "pitch_scale", "intonation_scale", "assist_text_weight")
    for j in cfg["jobs"]:
        kw = {k: j[k] for k in keys if k in j}
        if j.get("accent"):
            kw["given_tone"] = accent_tones(j["text"], j["accent"])
        if j.get("assist_text"):
            kw.update(assist_text=j["assist_text"], use_assist_text=True)
        sr, audio = model.infer(text=j["text"], line_split=False, **kw)
        audio = np.asarray(audio)
        if audio.dtype != np.int16:
            audio = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
        with wave.open(j["out"], "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(audio.tobytes())
        print("ok", j["out"], flush=True)


if __name__ == "__main__":
    main()
