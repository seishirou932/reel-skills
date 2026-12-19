#!/usr/bin/env python3
"""AIナレーション(読み上げ音声)を作ってリールのタイムラインに並べる。

ナレーション定義(JSON)の各セリフを TTS で音声にし、指定の秒位置に置いた
1本の音声トラック(WAV)を書き出す。render.py の plan "voiceover" にそのまま渡せる。

  python3 tts.py narration.json -o narration.wav [--report report.json]
         [--patch-plan plan_v7.json plan_v8.json] [--provider draft]
  python3 tts.py --list-voices --provider elevenlabs|google

provider:
  elevenlabs  ElevenLabs API  (host api.elevenlabs.io, header xi-api-key)
  google      Google Cloud Text-to-Speech (host texttospeech.googleapis.com,
              header X-Goog-Api-Key)
  kokoro      APIキー不要。Kokoro-82M (Apache-2.0, 商用可) をこのコンテナの CPU で動かす。
              日本語の声: jf_alpha(既定・落ち着いた女性) jf_gongitsune jf_nezumi jf_tebukuro(女性)
              jm_kumo(男性)。初回に --setup-kokoro でモデル(約350MB)と辞書を入れる。
  draft       APIを呼ばない下書き。文字数から長さを見積もった無音を置く。
              キーが無くても尺に収まるか・プランが通るかを確認できる。

APIキーは環境のネットワークシークレットとしてプロキシが付ける前提(コードは
キーを持たない)。環境変数 ELEVENLABS_API_KEY / GOOGLE_TTS_API_KEY があればそれを使う。

ナレーション定義:
{
  "provider": "elevenlabs",
  "voice": "<voice_id または Google の voice name>",
  "model": "eleven_multilingual_v2",          # ElevenLabs のみ
  "speed": 1.0,                                # 話速(1.0=標準)
  "settings": {"stability": 0.5, ...},        # ElevenLabs voice_settings を上書き
  "end": 38.7,                                 # 動画の尺(最後のセリフの締切)
  "gap": 0.15,                                 # 次のセリフとの最小の間(秒)
  "max_tempo": 1.15,                           # 尺に収めるための最大早回し
  "lines": [
    {"at": 0.15, "text": "大阪で、韓国発の…", "say": "(読み方を直したいときだけ)",
     "until": 6.3}                             # 省略時は次のセリフの at - gap
  ]
}
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("TTS_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "reel-tts"))
SR = 48000

DEFAULT_VOICE = {
    # ElevenLabs: 日本語も読める多言語ボイス。--list-voices で選び直す。
    "elevenlabs": "",
    # Google: 落ち着いた女性の声。男性は ja-JP-Neural2-C / D
    "google": "ja-JP-Neural2-B",
    "kokoro": "jf_alpha",
    "draft": "draft",
}
KOKORO_DIR = os.path.join(CACHE, "kokoro")
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_KOKORO = {}


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg failed:\n" + " ".join(cmd) + "\n" + r.stderr[-2000:])
    return r.stdout


def duration(path):
    out = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
              "-of", "default=nw=1:nk=1", path])
    return float(out.strip())


def _session():
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = "reel-skills-tts/1.0"
    return s


def _check(r):
    if r.status_code >= 400:
        msg = r.text[:600]
        if r.status_code in (401, 403):
            msg += ("\n→ APIキーが届いていない可能性。環境の Network secrets に"
                    "ホストとヘッダーを登録したか、新しいセッションか確認する。")
        sys.exit(f"TTS API error {r.status_code}: {msg}")


# ---------------------------------------------------------------- providers
def synth_elevenlabs(text, cfg, out_mp3):
    voice = cfg.get("voice") or DEFAULT_VOICE["elevenlabs"]
    if not voice:
        sys.exit("ElevenLabs は voice(voice_id) が必要。--list-voices で探す。")
    key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
    vs = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0,
          "use_speaker_boost": True}
    vs.update(cfg.get("settings", {}))
    if cfg.get("speed"):
        vs["speed"] = float(cfg["speed"])
    body = {"text": text, "model_id": cfg.get("model", "eleven_multilingual_v2"),
            "voice_settings": vs}
    if cfg.get("language_code"):
        body["language_code"] = cfg["language_code"]
    r = _session().post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": key, "Accept": "audio/mpeg"},
        json=body, timeout=120)
    _check(r)
    with open(out_mp3, "wb") as f:
        f.write(r.content)


def synth_google(text, cfg, out_mp3):
    import base64
    key = os.environ.get("GOOGLE_TTS_API_KEY", "proxy-injected")
    name = cfg.get("voice") or DEFAULT_VOICE["google"]
    body = {"input": {"ssml": text} if text.lstrip().startswith("<speak") else {"text": text},
            "voice": {"languageCode": "-".join(name.split("-")[:2]) or "ja-JP", "name": name},
            "audioConfig": {"audioEncoding": "MP3", "sampleRateHertz": SR,
                            "speakingRate": float(cfg.get("speed", 1.0)),
                            "pitch": float(cfg.get("pitch", 0.0))}}
    r = _session().post("https://texttospeech.googleapis.com/v1/text:synthesize",
                        headers={"X-Goog-Api-Key": key}, json=body, timeout=120)
    _check(r)
    with open(out_mp3, "wb") as f:
        f.write(base64.b64decode(r.json()["audioContent"]))


def synth_draft(text, cfg, out_mp3):
    # 日本語ナレーションは だいたい 7.5文字/秒。句読点は 0.25秒の間。
    body = [c for c in text if c not in "、。，．！？!?・ 　"]
    pauses = sum(text.count(c) for c in "、。！？!?")
    sec = len(body) / (7.5 * float(cfg.get("speed", 1.0))) + 0.25 * pauses + 0.2
    sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        f"anullsrc=r={SR}:cl=mono", "-t", f"{sec:.3f}", "-c:a", "libmp3lame", out_mp3])


def setup_kokoro():
    """kokoro-onnx・日本語の読み(misaki + fugashi + unidic-lite)・モデルを入れる。"""
    sh_ok = lambda c: subprocess.run(c, shell=True).returncode == 0
    sh_ok(f"{sys.executable} -m pip install -q kokoro-onnx fugashi jaconv mojimoji regex")
    sh_ok(f"{sys.executable} -m pip install -q --no-deps misaki")
    try:
        import unidic_lite  # noqa: F401
    except ImportError:
        # unidic-lite は新しい setuptools でビルドに失敗するので、ソースから辞書だけ置く
        import site, tarfile, glob, shutil
        d = tempfile.mkdtemp(prefix="unidic_")
        sh_ok(f"{sys.executable} -m pip download -q unidic-lite --no-deps --no-binary :all: "
              f"--no-build-isolation -d {d}")
        tarfile.open(glob.glob(os.path.join(d, "unidic-lite-*.tar.gz"))[0]).extractall(d)
        src = glob.glob(os.path.join(d, "unidic-lite-*", "unidic_lite"))[0]
        shutil.copytree(src, os.path.join(site.getsitepackages()[0], "unidic_lite"), dirs_exist_ok=True)
    os.makedirs(KOKORO_DIR, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        dst = os.path.join(KOKORO_DIR, f)
        if not os.path.exists(dst) or os.path.getsize(dst) == 0:
            sh_ok(f"curl -sSL -o {dst}.part {KOKORO_URL}{f} && mv {dst}.part {dst}")
    print("kokoro ready:", KOKORO_DIR)


def synth_kokoro(text, cfg, out_mp3):
    if not _KOKORO:
        try:
            from kokoro_onnx import Kokoro
            from misaki import ja
        except ImportError:
            sys.exit("kokoro が入っていない。先に: python3 tts.py --setup-kokoro")
        _KOKORO["tts"] = Kokoro(os.path.join(KOKORO_DIR, "kokoro-v1.0.onnx"),
                                os.path.join(KOKORO_DIR, "voices-v1.0.bin"))
        _KOKORO["g2p"] = ja.JAG2P()
    if text.startswith("[ph]"):        # 読みの細かい修正: say に音素を直接書く
        ph = text[4:].strip()
    else:
        ph = _KOKORO["g2p"](text)
        ph = ph[0] if isinstance(ph, tuple) else ph
    audio, sr = _KOKORO["tts"].create(ph, voice=cfg.get("voice") or DEFAULT_VOICE["kokoro"],
                                      speed=float(cfg.get("speed", 1.0)), lang="ja",
                                      is_phonemes=True)
    raw = out_mp3 + ".f32"
    audio.astype("float32").tofile(raw)
    sh(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", raw,
        "-c:a", "libmp3lame", "-q:a", "2", out_mp3])
    os.remove(raw)


PROVIDERS = {"elevenlabs": synth_elevenlabs, "google": synth_google, "kokoro": synth_kokoro,
             "draft": synth_draft}


def list_voices(provider):
    if provider == "elevenlabs":
        key = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
        r = _session().get("https://api.elevenlabs.io/v1/voices",
                           headers={"xi-api-key": key}, timeout=60)
        _check(r)
        for v in r.json().get("voices", []):
            lab = v.get("labels") or {}
            print(f"{v['voice_id']}\t{v.get('name')}\t{lab.get('gender', '')}\t"
                  f"{lab.get('age', '')}\t{lab.get('accent', '')}\t{lab.get('description', '')}")
    elif provider == "google":
        key = os.environ.get("GOOGLE_TTS_API_KEY", "proxy-injected")
        r = _session().get("https://texttospeech.googleapis.com/v1/voices",
                           params={"languageCode": "ja-JP"},
                           headers={"X-Goog-Api-Key": key}, timeout=60)
        _check(r)
        for v in r.json().get("voices", []):
            print(f"{v['name']}\t{v.get('ssmlGender')}\t{v.get('naturalSampleRateHertz')}")
    elif provider == "kokoro":
        print("jf_alpha\tfemale (既定・落ち着いた標準の声)\njf_gongitsune\tfemale\n"
              "jf_nezumi\tfemale\njf_tebukuro\tfemale\njm_kumo\tmale")
    else:
        sys.exit("--list-voices は elevenlabs / google / kokoro のみ")


# ---------------------------------------------------------------- build
def synth_cached(provider, text, cfg):
    sig = json.dumps({"p": provider, "t": text, "v": cfg.get("voice"), "m": cfg.get("model"),
                      "s": cfg.get("settings"), "sp": cfg.get("speed"), "pi": cfg.get("pitch"),
                      "lc": cfg.get("language_code")}, sort_keys=True, ensure_ascii=False)
    h = hashlib.sha1(sig.encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{provider}_{h}.mp3")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        part = path[:-4] + ".part.mp3"
        PROVIDERS[provider](text, cfg, part)
        os.replace(part, path)
    return path


def build(cfg, out_wav, provider=None):
    provider = provider or cfg.get("provider", "elevenlabs")
    if provider not in PROVIDERS:
        sys.exit(f"unknown provider {provider}")
    lines = sorted(cfg["lines"], key=lambda l: float(l["at"]))
    gap = float(cfg.get("gap", 0.15))
    max_tempo = float(cfg.get("max_tempo", 1.15))
    end = cfg.get("end")
    tmp = tempfile.mkdtemp(prefix="tts_")
    report, inputs, chains = [], [], []
    for i, ln in enumerate(lines):
        at = float(ln["at"])
        if "until" in ln:
            until = float(ln["until"])
        elif i + 1 < len(lines):
            until = float(lines[i + 1]["at"]) - gap
        else:
            until = float(end) if end is not None else at + 60
        text = ln.get("say") or ln["text"]
        src = synth_cached(provider, text, cfg)
        # 前後の無音を削って長さをそろえる
        trimmed = os.path.join(tmp, f"l{i}.wav")
        sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-af",
            "silenceremove=start_periods=1:start_threshold=-50dB,"
            "areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
            f"aresample={SR}", "-ac", "1", trimmed])
        try:
            dur = duration(trimmed)
        except ValueError:          # draft(無音)は全部削れる
            dur = 0.0
        if dur == 0.0:
            trimmed, dur = src, duration(src)
        window = until - at
        tempo = 1.0
        if dur > window and window > 0:
            tempo = min(dur / window, max_tempo)
        final = dur / tempo
        status = "ok" if final <= window + 1e-3 else "OVER"
        report.append({"at": round(at, 3), "end": round(at + final, 3), "until": round(until, 3),
                       "dur": round(dur, 3), "tempo": round(tempo, 3), "status": status,
                       "text": ln["text"]})
        inputs += ["-i", trimmed]
        ms = int(round(at * 1000))
        chain = f"[{i}:a]aresample={SR}"
        if tempo > 1.0001:
            chain += f",atempo={tempo:.4f}"
        chains.append(chain + f",adelay={ms}|{ms}[n{i}]")
    total = float(end) if end is not None else max(r["end"] for r in report) + 0.5
    fc = ";".join(chains) + ";" + "".join(f"[n{i}]" for i in range(len(lines))) + \
        f"amix=inputs={len(lines)}:duration=longest:normalize=0,apad,atrim=0:{total:.3f}"
    if provider != "draft":
        fc += ",loudnorm=I=-16:TP=-1.5:LRA=11"
    fc += f",aresample={SR},aformat=channel_layouts=stereo[out]"
    sh(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc,
        "-map", "[out]", "-c:a", "pcm_s16le", out_wav])
    return report


def patch_plan(src_plan, dst_plan, narration_wav, cfg):
    plan = json.load(open(src_plan, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(dst_plan))
    plan["voiceover"] = {"src": os.path.relpath(os.path.abspath(narration_wav), base),
                         "start": 0, "volume": float(cfg.get("volume", 1.0))}
    bgm = plan.get("bgm")
    if bgm:
        bgm["duck"] = True
        bgm["volume"] = float(cfg.get("bgm_volume", min(bgm.get("volume", 0.4), 0.4)))
    out = plan.get("output", "output.mp4")
    root, ext = os.path.splitext(out)
    plan["output"] = cfg.get("output") or (root + "_vo" + ext)
    # 元プランからの相対パスを新プランの場所に合わせる
    sbase = os.path.dirname(os.path.abspath(src_plan))
    if sbase != base:
        sys.exit("--patch-plan の入出力は同じフォルダに置く")
    json.dump(plan, open(dst_plan, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("narration", nargs="?")
    ap.add_argument("-o", "--output", default="narration.wav")
    ap.add_argument("--provider", choices=list(PROVIDERS))
    ap.add_argument("--report")
    ap.add_argument("--patch-plan", nargs=2, metavar=("IN_PLAN", "OUT_PLAN"))
    ap.add_argument("--list-voices", action="store_true")
    ap.add_argument("--setup-kokoro", action="store_true", help="キー不要の kokoro を準備する")
    a = ap.parse_args()
    if a.setup_kokoro:
        setup_kokoro()
        return
    if a.list_voices:
        list_voices(a.provider or "elevenlabs")
        return
    if not a.narration:
        ap.error("narration JSON が必要")
    cfg = json.load(open(a.narration, encoding="utf-8"))
    report = build(cfg, a.output, a.provider)
    over = 0
    for r in report:
        mark = "" if r["status"] == "ok" else "  ← 枠に収まらない"
        over += r["status"] != "ok"
        print(f"{r['at']:6.2f}-{r['end']:6.2f} (枠 {r['until']:6.2f}) x{r['tempo']:.2f} "
              f"{r['text']}{mark}")
    if a.report:
        json.dump(report, open(a.report, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if a.patch_plan:
        patch_plan(a.patch_plan[0], a.patch_plan[1], a.output, cfg)
        print("plan:", a.patch_plan[1])
    print("narration:", a.output, f"({'OVER ' + str(over) if over else 'all fit'})")


if __name__ == "__main__":
    main()
