#!/usr/bin/env python3
"""JSON の編集プランから縦型リール(1080x1920)を書き出す。ffmpeg だけで動く。

usage: python3 render.py plan.json [--preview]
  --preview : 540x960・高速プリセットで素早く確認用を書き出す

plan.json の例は ../templates/plan.example.json を参照。
"""
import argparse, json, math, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MAKE_ASS = os.path.join(HERE, "..", "..", "reel-captions", "scripts", "make_ass.py")


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(" ".join(map(str, cmd)), file=sys.stderr)
        sys.exit(r.stderr[-3000:])
    return r


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                        "-show_entries", "stream=index", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def duration(path):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def atempo_chain(speed):
    parts, s = [], speed
    while s > 2.0:
        parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    parts.append(f"atempo={s:.5f}")
    return ",".join(parts)


def is_image(path):
    return os.path.splitext(path)[1].lower() in (".jpg", ".jpeg", ".png", ".webp", ".heic")


def render_segment(i, c, W, H, FPS, tmp, base_dir, crf, preset):
    src = os.path.join(base_dir, c["src"]) if not os.path.isabs(c["src"]) else c["src"]
    speed = float(c.get("speed", 1.0))
    image = is_image(src)
    if image:
        seg_in, seg_len = 0.0, float(c.get("duration", 2.0))
        src_len = seg_len
    else:
        seg_in = float(c.get("in", 0.0))
        seg_out = float(c["out"]) if "out" in c else duration(src)
        src_len = seg_out - seg_in
        seg_len = src_len / speed
    fit = c.get("fit", "cover")
    zoom = float(c.get("zoom", 1.0))
    kb = c.get("kenburns")  # 例: [1.0, 1.15] 開始倍率→終了倍率
    cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"

    v = []
    if not image and speed != 1.0:
        v.append(f"setpts=PTS/{speed}")
    if fit == "blur":
        v.append(f"split[a][b];[a]{cover},boxblur=30:2[bg];"
                 f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
                 f"[bg][fg]overlay=(W-w)/2:(H-h)/2")
    elif fit == "contain":
        v.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                 f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={c.get('pad_color', 'black')}")
    else:
        v.append(cover)
        if "focus_x" in c:  # 横動画を縦に切り抜くときの横位置 0.0(左)〜1.0(右)
            v[-1] = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
                     f"crop={W}:{H}:(iw-{W})*{float(c['focus_x'])}:(ih-{H})/2")
    punch = c.get("punch_in")  # 例: 1.25 → 冒頭0.3秒で1.25倍から等倍へ素早く戻る
    pdur = float(c.get("punch_duration", 0.3))
    fx, fy = c.get("zoom_focus", [0.5, 0.5])  # ズームの中心 (0〜1)。目元に寄るなら [0.5, 0.3] など
    if kb or punch or zoom != 1.0:
        terms = [f"{zoom}"]
        if kb:
            z0, z1 = map(float, kb)
            terms.append(f"({z0}+({z1}-{z0})*t/{seg_len:.4f})")
        if punch:
            terms.append(f"(1+({float(punch)}-1)*pow(max(0,1-t/{pdur}),2))")
        zexpr = "*".join(terms)
        dyn = bool(kb or punch)
        v.append(f"scale=w='trunc({W}*{zexpr}/2)*2':h=-2"
                 + (":eval=frame" if dyn else "") + ":flags=bicubic,"
                 f"crop={W}:{H}:'(iw-{W})*{fx}':'(ih-{H})*{fy}'")
    if c.get("hflip"):
        v.append("hflip")
    if "eq" in c:  # 例: {"brightness":0.03,"contrast":1.1,"saturation":1.2}
        v.append("eq=" + ":".join(f"{k}={val}" for k, val in c["eq"].items()))
    v.append(f"fps={FPS},setsar=1,format=yuv420p")
    vf = "[0:v]" + ",".join(v) + "[v]"

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if image:
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{seg_len:.4f}", "-i", src]
    else:
        cmd += ["-ss", f"{seg_in:.4f}", "-t", f"{src_len:.4f}", "-i", src]
    use_src_audio = (not image) and (not c.get("mute")) and has_audio(src)
    if use_src_audio:
        af = [atempo_chain(speed)] if speed != 1.0 else []
        af += [f"volume={c.get('volume', 1.0)}",
               "aresample=48000", "aformat=channel_layouts=stereo"]
        af_s = "[0:a]" + ",".join(af) + "[a]"
    else:
        cmd += ["-f", "lavfi", "-t", f"{seg_len:.4f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        af_s = "[1:a]anull[a]"
    out = os.path.join(tmp, f"seg_{i:03d}.mp4")
    cmd += ["-filter_complex", vf + ";" + af_s, "-map", "[v]", "-map", "[a]",
            "-t", f"{seg_len:.4f}", "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out]
    sh(cmd)
    return out, duration(out)


def join(segs, lens, trans, tmp, clips, fps):
    """trans: 全体の既定 {"type","duration"}。clips[k]["transition"] で k 番目の直前のカットを上書き。
    type は ffmpeg xfade の名前 (fade, fadewhite, fadeblack, dissolve, zoomin, slideup,
    smoothleft, circleopen, wipeleft, radial, pixelize など) または "none"。"""
    out = os.path.join(tmp, "joined.mp4")
    default = trans or {"type": "none"}
    cuts = [clips[k].get("transition", default) for k in range(1, len(segs))]
    if len(segs) == 1 or all(c.get("type", "none") == "none" for c in cuts):
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{s}'\n" for s in segs)
        sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
            "-c", "copy", out])
        return out
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for s in segs:
        cmd += ["-i", s]
    # concat と xfade を混ぜると時間の単位(timebase)が食い違うので、全入力を同じ単位にそろえる
    fc = [f"[{k}:v]settb=AVTB[in{k}]" for k in range(len(segs))]
    vprev, aprev, t = "[in0]", "[0:a]", lens[0]
    for k in range(1, len(segs)):
        c = cuts[k - 1]
        ttype = c.get("type", "none")
        d = float(c.get("duration", 0.25))
        vo, ao = f"[v{k}]", f"[a{k}]"
        if ttype == "none":
            # ハードカットは xfade を使わずにそのままつなぐ。1フレームの xfade だと、
            # 直前クリップの最後のフレームちょうどで切り替えるときに映像が途切れる
            fc.append(f"{vprev}{aprev}[in{k}][{k}:a]concat=n=2:v=1:a=1{vo}{ao}")
            vprev, aprev = vo, ao
            t += lens[k]
            continue
        t -= d
        # 開始位置はフレーム境界に切り捨てる。四捨五入で直前の最終フレームより後ろになると、
        # xfade が来ないフレームを待って映像がそこで途切れる (1フレームのハードカットで起きる)
        off = max(0.0, math.floor(t * fps + 1e-6) / fps - 0.0005)
        fc.append(f"{vprev}[in{k}]xfade=transition={ttype}:duration={d:.4f}:offset={off:.4f}{vo}")
        fc.append(f"{aprev}[{k}:a]acrossfade=d={d:.4f}{ao}")
        vprev, aprev = vo, ao
        t += lens[k]
    cmd += ["-filter_complex", ";".join(fc), "-map", vprev, "-map", aprev,
            "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac",
            "-b:a", "192k", out]
    sh(cmd)
    return out


def look_filters(look):
    """全体の画づくり。look = {"glow":0.25,"warmth":0.04,"saturation":1.05,"contrast":1.03,
    "brightness":0.01,"vignette":0.35,"grain":4,"sharpen":0.4,"flashes":[秒,...]}"""
    f = []
    if not look:
        return f
    eq = {k: look[k] for k in ("saturation", "contrast", "brightness", "gamma") if k in look}
    if eq:
        f.append("eq=" + ":".join(f"{k}={v}" for k, v in eq.items()))
    if look.get("warmth"):
        w = float(look["warmth"])
        f.append(f"colorbalance=rm={w}:gm={w * 0.3}:bm={-w}:rh={w * 0.5}:bh={-w * 0.5}")
    if look.get("glow"):
        g = float(look["glow"])
        f.append(f"format=gbrp,split[gl_a][gl_b];[gl_b]gblur=sigma={look.get('glow_radius', 30)}[gl_c];"
                 f"[gl_a][gl_c]blend=all_mode=screen:all_opacity={g},format=yuv420p")
    if look.get("sharpen"):
        f.append(f"unsharp=5:5:{look['sharpen']}:5:5:0")
    if look.get("vignette"):
        f.append(f"vignette=angle={0.3 + float(look['vignette'])}")
    if look.get("grain"):
        f.append(f"noise=alls={look['grain']}:allf=t")
    fl = look.get("flashes") or []
    if fl:  # 指定秒に白く光るフラッシュ
        e = "+".join(f"0.55*exp(-pow((t-{float(x):.3f})/0.07,2))" for x in fl)
        f.append(f"eq=brightness='{e}':eval=frame")
    return f


def _p(base_dir, path):
    return path if os.path.isabs(path) else os.path.join(base_dir, path)


def finalize(joined, plan, base_dir, tmp, out, crf, preset, W, H):
    total = duration(joined)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", joined]
    idx = 1
    fc = []
    # 1) 画づくり
    lf = look_filters(plan.get("look"))
    fc.append("[0:v]" + (",".join(lf) if lf else "null") + "[base0]")
    vlast = "[base0]"
    # 2) オーバーレイ (キラキラ等の透過動画)。テロップより下に重ねる
    for k, ov in enumerate(plan.get("overlays", [])):
        st = float(ov.get("start", 0))
        cmd += ["-i", _p(base_dir, ov["src"])]
        dur = ov.get("duration")
        en = st + float(dur) if dur else total
        op = float(ov.get("opacity", 1.0))
        fc.append(f"[{idx}:v]scale={1080}:{1920},format=rgba,"
                  f"colorchannelmixer=aa={op},setpts=PTS-STARTPTS+{st}/TB[ov{k}]")
        fc.append(f"{vlast}[ov{k}]overlay=0:0:eof_action=pass:enable='between(t,{st},{en:.3f})'[base{k + 1}]")
        vlast = f"[base{k + 1}]"
        idx += 1
    # 3) テロップ
    vchain = []
    cap = plan.get("captions")
    if cap:
        if isinstance(cap, (list, dict)):
            cj = os.path.join(tmp, "captions.json")
            json.dump(cap if isinstance(cap, dict) else {"items": cap},
                      open(cj, "w", encoding="utf-8"), ensure_ascii=False)
            ass = os.path.join(tmp, "captions.ass")
            sh([sys.executable, MAKE_ASS, cj, "-o", ass])
        else:
            ass = _p(base_dir, cap)
        esc = ass.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        vchain.append(f"ass='{esc}'")
    if (W, H) != (1080, 1920):
        vchain.append(f"scale={W}:{H}")
    vchain.append("format=yuv420p")
    fc.append(vlast + ",".join(vchain) + "[v]")

    # 4) 音: 素材音声 + アフレコ → BGM(ダッキング) → 効果音 → ラウドネス
    voice_vol = plan.get("voice_volume", 1.0)
    vo = plan.get("voiceover")
    if vo:
        cmd += ["-i", _p(base_dir, vo["src"])]
        ms = int(float(vo.get("start", 0)) * 1000)
        fc.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                  f"volume={vo.get('volume', 1.0)},adelay={ms}|{ms},apad[vo]")
        fc.append(f"[0:a]volume={voice_vol}[src];[src][vo]amix=inputs=2:duration=first:"
                  "normalize=0[voicebus]")
        idx += 1
    else:
        fc.append(f"[0:a]volume={voice_vol}[voicebus]")
    bgm = plan.get("bgm")
    if bgm:
        cmd += ["-stream_loop", "-1", "-ss", str(bgm.get("start", 0)), "-i", _p(base_dir, bgm["src"])]
        fo = float(bgm.get("fade_out", 1.0))
        b = (f"[{idx}:a]atrim=0:{total:.4f},asetpts=PTS-STARTPTS,"
             f"volume={bgm.get('volume', 0.25)},afade=t=in:d={bgm.get('fade_in', 0.3)},"
             f"afade=t=out:st={max(total - fo, 0):.4f}:d={fo},"
             "aresample=48000,aformat=channel_layouts=stereo")
        idx += 1
        if bgm.get("duck", True):
            fc.append("[voicebus]asplit=2[voice][sc]")
            fc.append(b + "[bgraw]")
            fc.append("[bgraw][sc]sidechaincompress=threshold=0.03:ratio=8:"
                      "attack=20:release=300[bg]")
        else:
            fc.append("[voicebus]anull[voice]")
            fc.append(b + "[bg]")
        fc.append("[voice][bg]amix=inputs=2:duration=first:normalize=0[mix]")
    else:
        fc.append("[voicebus]anull[mix]")
    sfx = plan.get("sfx", [])
    if sfx:
        labels = []
        for k, e in enumerate(sfx):
            cmd += ["-i", _p(base_dir, e["src"])]
            ms = int(float(e["at"]) * 1000)
            fc.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                      f"volume={e.get('volume', 0.5)},adelay={ms}|{ms}[sfx{k}]")
            labels.append(f"[sfx{k}]")
            idx += 1
        fc.append("[mix]" + "".join(labels) +
                  f"amix=inputs={len(labels) + 1}:duration=first:normalize=0[mix2]")
        alast = "[mix2]"
    else:
        alast = "[mix]"
    lufs = plan.get("loudness", -14)
    fc.append(f"{alast}loudnorm=I={lufs}:TP=-1.5:LRA=11,aresample=48000[a]")

    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
            "-t", f"{total:.4f}",
            "-c:v", "libx264", "-profile:v", "high", "-crf", str(crf), "-preset", preset,
            "-maxrate", "12M", "-bufsize", "24M", "-r", str(plan.get("fps", 30)),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out]
    sh(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--keep", action="store_true", help="中間ファイルを残す")
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding="utf-8"))
    base_dir = os.path.dirname(os.path.abspath(a.plan))
    FPS = plan.get("fps", 30)
    W, H = 1080, 1920
    crf, preset = (plan.get("crf", 18), plan.get("preset", "medium"))
    outW, outH = (540, 960) if a.preview else (W, H)
    if a.preview:
        crf, preset = 26, "veryfast"
    out = plan.get("output", "output.mp4")
    out = out if os.path.isabs(out) else os.path.join(base_dir, out)
    if a.preview:
        out = os.path.splitext(out)[0] + "_preview.mp4"
    os.makedirs(os.path.dirname(out), exist_ok=True)

    tmp = tempfile.mkdtemp(prefix="reel_")
    try:
        segs, lens = [], []
        for i, c in enumerate(plan["clips"]):
            s, l = render_segment(i, c, W, H, FPS, tmp, base_dir,
                                  16 if not a.preview else 22,
                                  "fast" if not a.preview else "ultrafast")
            segs.append(s); lens.append(l)
            print(f"  clip {i}: {c['src']} → {l:.2f}s")
        joined = join(segs, lens, plan.get("transition"), tmp, plan["clips"], FPS)
        finalize(joined, plan, base_dir, tmp, out, crf, preset, outW, outH)
    finally:
        if a.keep:
            print("tmp:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"done: {out} ({duration(out):.2f}s)")


if __name__ == "__main__":
    main()
