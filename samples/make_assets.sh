#!/usr/bin/env bash
# サンプル用のダミー映像(グラデーション)と合成ナレーションを samples/assets/ に作る
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p assets out; cd assets
g() { ffmpeg -y -v error -f lavfi -i "gradients=s=540x960:r=30:d=7:$2" -vf "${3:-null}" -c:v libx264 -crf 20 -pix_fmt yuv420p "$1.mp4"; }
g pop1 "c0=0xFF3CAC:c1=0x784BA0:c2=0x2B86C5:nb_colors=3:type=linear:speed=0.04"
g pop2 "c0=0xFEE140:c1=0xFA709A:nb_colors=2:type=radial:speed=0.05"
g pop3 "c0=0x08AEEA:c1=0x2AF598:nb_colors=2:type=spiral:speed=0.03"
g pop4 "c0=0xFF9A8B:c1=0xFF6A88:c2=0xFF99AC:nb_colors=3:type=circular:speed=0.04"
G="noise=alls=14:allf=t+u,vignette=PI/4"
g lofi1 "c0=0xE8D5B9:c1=0xB5838D:nb_colors=2:type=linear:speed=0.008" "$G"
g lofi2 "c0=0xA3B18A:c1=0xDAD7CD:nb_colors=2:type=radial:speed=0.008" "$G"
g lofi3 "c0=0xF4A261:c1=0xE9C46A:c2=0x8D6E63:nb_colors=3:type=linear:speed=0.01" "$G"
g lofi4 "c0=0x9C89B8:c1=0xF0E6EF:nb_colors=2:type=circular:speed=0.008" "$G"
C="vignette=PI/3.2,eq=contrast=1.1"
g cine1 "c0=0x0F2027:c1=0x203A43:c2=0x2C5364:nb_colors=3:type=linear:speed=0.006" "$C"
g cine2 "c0=0x141E30:c1=0x243B55:nb_colors=2:type=radial:speed=0.006" "$C"
g cine3 "c0=0x2C3E50:c1=0xFD746C:nb_colors=2:type=linear:speed=0.008" "$C"
g cine4 "c0=0x0B0B0F:c1=0xFF8C42:c2=0x3A1C71:nb_colors=3:type=radial:speed=0.01" "$C"
python3 -c "import pyopenjtalk" 2>/dev/null || pip install -q pyopenjtalk-plus
python3 - <<'PY'
import pyopenjtalk, numpy as np, wave
x, sr = pyopenjtalk.tts('朝が苦手な人、必見です。たった三つの習慣で、朝がラクになります。一つ目、起きたらカーテンを開ける。二つ目、コップ一杯の水を飲む。三つ目、五分だけ体を動かす。保存して、明日から試してみてね。', speed=1.15)
x = np.clip(x, -32768, 32767).astype(np.int16)
w = wave.open('narration.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes()); w.close()
PY
echo "assets ready. 例: python3 ../../.claude/skills/reel-edit/scripts/render.py ../plans/A_pop.json"
