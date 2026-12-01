# 5. 動画演出16選 — フルAIでできる画面演出（D01–D16）

テロップ単体ではなく、**画面全体の見せ方**を変える演出。1本の動画でテンポに変化をつけ、「編集ソフトを開かずに」凝った動画を量産するための部品。

## 進め方（必ずこの順番）
1. **案件ごとに演出集を作る**: クライアント・ジャンルの要望に合わせて、この16選と 01〜04 の技法から使うものを選び、`reels/work/direction.md` に「演出名・設定・使う条件（どんな発言のとき）」を書く。
2. **各演出の使用タイミングを細かく指定する**: 文字起こし（`captions.json`）を読み、「何秒〜何秒・どの演出・どの文言/素材」の表を作る（SKILL.md の「演出集の作り方」）。ユーザーに表を見せて確認してから作る。
3. 素材（画像・テロップ・プラン）を作って書き出し、要所のフレームを Read で確認する。

## 部品の作り方
- **画像（ボード・図解・テープ・舞台・背景）**: `scripts/graphics.py` で 1080x1920 のPNGを作る。
  ```bash
  mkdir -p reels/work/gfx
  python3 .claude/skills/reel-telop/scripts/graphics.py steps -o reels/work/gfx/steps_1.png --title "AIに任せる3つの作業" --items "カット,テロップ,BGM" --upto 1
  ```
  透過PNGは `plan.json` の `overlays`（`{"src":"gfx/steps_1.png","start":秒,"duration":秒}`、パスはプランファイルからの相対）、不透明の背景は `clips` の `src`（`duration` 秒の静止画クリップ）に使う。
- **テロップ・図形・アニメ**: `make_ass.py` の項目（02-design.md / 03-motion.md 参照）。
- **映像の加工**: `clips[].eq`（明るさ・彩度）、`clips[].vf`（任意の ffmpeg フィルタ）、`look.vf`（全体、`enable='between(t,a,b)'` で時間指定）、`clips[].transition`（切り替え）。
- **画面分割（D08・D09）**: ffmpeg で先に1本の動画に合成してから `clips` に入れる。
- **効果音**: `python3 .claude/skills/reel-effects/scripts/sfx.py reels/input/sfx`（pop / swipe / whoosh / sparkle / ding）。

色の目安（紫系のテック・ビジネスの例。案件ごとに演出集で決める）: メイン紫 `#5B2BB5`（ASS `&HB52B5B&`）、濃紺 `#1E1440`、金 `#FFD43B`（`&H3BD4FF&`）、ピンク `#FF4FA0`（`&HA04FFF&`）。

---

## D01 嬉しい強調テロップ
- **目的**: 成果・喜びの一言を、紫と金で弾ませて祝福感を出す。
- **使う場面**: 「初案件決まった！」「目標達成！」など成功・達成の発言。1本に1〜2回。
- **実装方法**: 紫の箱（`pill`）に金のグラデーション文字（`\clip` で上下2色）、`bounce` 相当で弾ませ、キラキラ素材と効果音 sparkle を重ねる。
  ```json
  {"start":4.2,"end":6.0,"text":"初案件決まった！","style":"pill","size":80,"pos_xy":[540,1300],"layer":1,"tags":"\\3c&HB52B5B&\\1c&H7CE8FF&\\clip(0,0,1080,1300)\\fscx0\\fscy0\\t(0,140,\\fscx118\\fscy118)\\t(140,230,\\fscx94\\fscy94)\\t(230,300,\\fscx100\\fscy100)"},
  {"start":4.2,"end":6.0,"text":"初案件決まった！","style":"pill","size":80,"pos_xy":[540,1300],"layer":1,"tags":"\\3c&HB52B5B&\\1c&H2AA9E0&\\clip(0,1300,1080,1920)\\fscx0\\fscy0\\t(0,140,\\fscx118\\fscy118)\\t(140,230,\\fscx94\\fscy94)\\t(230,300,\\fscx100\\fscy100)"}
  ```
  ```bash
  python3 .claude/skills/reel-effects/scripts/sparkle.py -o reels/input/sparkle.mov --seconds 2 --region 140,1150,940,1450 --burst
  ```
  プラン: `"overlays":[{"src":"../input/sparkle.mov","start":4.2,"duration":2}]`、`"sfx":[{"src":"../input/sfx/sfx_sparkle.wav","at":4.2,"volume":0.3}]`、`"look":{"flashes":[4.2]}`
- **指示の例文**: 「成果の一言を紫と金で弾ませて」

## D02 落ち込みテロップ
- **目的**: 悩み・失敗の一言を暗く沈ませて、共感とストーリーの落差を作る。
- **使う場面**: 「誰にも相談できない」「全然伸びなかった」など、悩み・ビフォーの場面（D01 の前振りに効く）。
- **実装方法**: 映像を暗く・彩度低く（クリップの `eq`＋周辺減光）、文字は青みのグレーで、上からゆっくり沈むように `move`（ease out、0.8秒）。「…」で終える。
  ```json
  {"src":"../input/a.mp4","in":10.0,"out":12.5,"eq":{"brightness":-0.08,"saturation":0.55,"contrast":1.05},"vf":"vignette=angle=0.9"}
  ```
  ```json
  {"start":0.3,"end":2.5,"text":"誰にも相談できない…","pos_xy":[540,1300],"color":"#9AA7C7","tags":"\\3c&H40281A&\\bord5\\blur1","move":{"from":[540,1220],"dur":0.8,"ease":"out","fade":true}}
  ```
  （テロップの時刻は完成動画の時間軸で指定する）
- **指示の例文**: 「悩みの一言を暗く沈ませて」

## D03 横いっぱいの帯
- **目的**: 一番伝えたい一言を、画面の横幅いっぱいの帯で見せる。
- **使う場面**: 結論・要点・数字（「編集時間は10分の1」）。1本に1〜3回。
- **実装方法**: 図形の帯（横1080px）を `\clip` で左から伸ばし、少し遅れて文字と小ラベルを出す。帯は画像でもよい（`graphics.py bar`）。
  ```json
  {"start":3.0,"end":5.5,"raw":true,"style":"telop","layer":0,"text":"{\\an7\\pos(0,1225)\\p1\\bord0\\shad0\\1c&HB52B5B&\\1a&H20&\\clip(0,1225,0,1375)\\t(0,250,0.5,\\clip(0,1225,1080,1375))}m 0 0 l 1080 0 1080 150 0 150{\\p0}"},
  {"start":3.0,"end":5.5,"raw":true,"style":"telop","layer":0,"text":"{\\an7\\pos(0,1225)\\p1\\bord0\\shad0\\1c&H3BD4FF&\\clip(0,1225,0,1375)\\t(0,250,0.5,\\clip(0,1225,1080,1375))}m 0 0 l 1080 0 1080 6 0 6 m 0 144 l 1080 144 1080 150 0 150{\\p0}"},
  {"start":3.15,"end":5.5,"text":"ポイント","style":"pill","size":36,"pos_xy":[540,1200],"layer":2,"tags":"\\3c&H3BD4FF&\\1c&H40141E&"},
  {"start":3.2,"end":5.5,"text":"編集時間は10分の1","size":80,"pos_xy":[540,1300],"layer":2,"anim":"fade"}
  ```
- **指示の例文**: 「一番伝えたい一言を横いっぱいの帯で出して」

## D04 コーナー見出し
- **目的**: 話題の変わり目に章名を大きく出し、構成をわかりやすくする。
- **使う場面**: 長めの解説の章の頭、「ここから本題」「次はやり方」。
- **実装方法**: グラデーション背景の静止画クリップ（1.2〜1.8秒）を章の頭に挟み、小さい「CORNER」ラベル＋章名（大）＋サブタイトル。前後のカットは `slideleft` か `fadewhite`、効果音 whoosh。
  ```bash
  python3 .claude/skills/reel-telop/scripts/graphics.py card -o reels/work/gfx/card.png --colors "#1B0B3B,#5B2BB5"
  ```
  ```json
  {"src":"gfx/card.png","duration":1.6,"kenburns":[1.0,1.04],"transition":{"type":"slideleft","duration":0.3}}
  ```
  ```json
  {"start":8.0,"end":9.6,"text":"C O R N E R","size":34,"pos_xy":[540,820],"color":"#FFD43B","tags":"\\bord0","anim":"spread"},
  {"start":8.05,"end":9.6,"text":"AIでテロップ自動化","style":"pillw","size":76,"pos_xy":[540,940],"anim":"pop"},
  {"start":8.2,"end":9.6,"text":"編集時間が10分の1になる仕組み","size":40,"pos_xy":[540,1050],"wrap":0,"tags":"\\bord0","anim":"fade"}
  ```
- **指示の例文**: 「話題の変わり目に章名を帯で出して」

## D05 手順の一覧ボード
- **目的**: 手順の全体像を一覧で見せ、1つずつ増やしていく。
- **使う場面**: 「AIに任せる3つの作業」など、手順・項目の列挙。話に合わせて1つずつ。
- **実装方法**: `graphics.py steps` で `--upto 1,2,3`（＋今の手順を `--active` で強調）の画像を作り、話す時刻に合わせて `overlays` を順に重ねる。項目が出るたびに pop 音。
  ```bash
  for k in 1 2 3; do python3 .claude/skills/reel-telop/scripts/graphics.py steps -o reels/work/gfx/steps_$k.png --title "AIに任せる3つの作業" --items "カット,テロップ,BGM" --upto $k --active $k; done
  ```
  ```json
  "overlays": [{"src":"gfx/steps_1.png","start":5.0,"duration":1.6},
               {"src":"gfx/steps_2.png","start":6.6,"duration":1.6},
               {"src":"gfx/steps_3.png","start":8.2,"duration":2.0}]
  ```
  人物を見せたいときは、人物を右下に小さく（ワイプ）するか、ボードを半透明にする。
- **指示の例文**: 「手順を1つずつ並べて見せて」

## D06 流れの図解
- **目的**: 作業の流れを箱と矢印でつなぎ、仕組みを一目で理解させる。
- **使う場面**: 「素材→AI編集→完成」などのプロセス、仕組み・ビジネスモデルの説明。
- **実装方法**: `graphics.py flow` で `--upto 1,2,3` の画像を作り、話に合わせて順に重ねる（D05 と同じ）。矢印が出る瞬間に swipe 音。
  ```bash
  for k in 1 2 3; do python3 .claude/skills/reel-telop/scripts/graphics.py flow -o reels/work/gfx/flow_$k.png --title "AI編集の流れ" --items "撮った素材,AIで編集,完成" --upto $k; done
  ```
  背景は暗くした映像（クリップの `eq` で `brightness:-0.15`）か D04 の card.png。
- **指示の例文**: 「作業の流れを矢印でつないで図解して」

## D07 伸びるグラフ
- **目的**: 数字の伸びを棒と線が伸びる動きで見せ、成果を実感させる。
- **使う場面**: 売上・再生数・作業時間の推移、ビフォーアフターの数値。
- **実装方法**: ASS の図形で棒を描き、**下端を基準（`\an1`）に `\fscy` を 0→100 に伸ばす**。棒ごとに少しずつ遅らせ、最後に数値を pop。数値は実データ（ユーザーに確認）を使う。Python で項目を生成:
  ```python
  import json
  vals, labels = [12, 30, 55, 100], ["1月", "2月", "3月", "4月"]   # 実データに置き換える
  st, en, base_y, left, bw, gap, hmax = 3.0, 7.0, 1380, 170, 120, 70, 650
  items = [{"start": st, "end": en, "raw": True, "style": "telop", "layer": 0,   # 軸線
            "text": "{\\an7\\pos(%d,%d)\\p1\\bord0\\shad0\\1c&HFFFFFF&}m 0 0 l %d 0 %d 4 0 4{\\p0}" % (left - 30, base_y, (bw + gap) * len(vals) + 40, (bw + gap) * len(vals) + 40)}]
  for k, v in enumerate(vals):
      x, h, d = left + k * (bw + gap), int(hmax * v / max(vals)), k * 200
      col = "&H3BD4FF&" if k == len(vals) - 1 else "&HFF8C7B&"   # 最後の棒だけ金
      items.append({"start": st, "end": en, "raw": True, "style": "telop", "layer": 1,
                    "text": "{\\an1\\pos(%d,%d)\\p1\\bord0\\shad0\\1c%s\\fscy0\\t(%d,%d,0.5,\\fscy100)}m 0 0 l %d 0 %d %d 0 %d{\\p0}" % (x, base_y, col, d, d + 500, bw, bw, h, h)})
      items.append({"start": st + (d + 500) / 1000, "end": en, "text": str(v), "size": 48, "pos_xy": [x + bw // 2, base_y - h - 40], "anim": "pop"})
      items.append({"start": st, "end": en, "text": labels[k], "style": "small", "size": 36, "pos_xy": [x + bw // 2, base_y + 40]})
  json.dump({"items": items}, open("reels/work/graph.json", "w", encoding="utf-8"), ensure_ascii=False)
  ```
  線グラフは折れ線を `\p1` で描き（`m x0 y0 l x1 y1 …` を太さぶんの幅で）、`\clip` を左から広げて伸ばす（03-motion.md 066 と同じ）。背景は D04 の card.png や暗くした映像。
- **指示の例文**: 「数字の伸びを棒と線で見せて」

## D08 ビフォーアフター
- **目的**: 変化の前と後を並べて、効果をはっきり見せる。
- **使う場面**: 編集前→後、ダイエット、掃除、作業時間の比較（「手作業」→「AI編集」）。
- **実装方法**:
  - **並べる（上下 or 左右）**: ffmpeg で1本に合成し、ラベル「BEFORE/AFTER」と矢印（`→ 1ヶ月で →` など）を ASS で。縦型は**上下分割**の方が各映像を大きく見せられる。
    ```bash
    ffmpeg -y -i reels/input/before.mp4 -i reels/input/after.mp4 -filter_complex \
      "[0:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,setsar=1[a];[1:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,setsar=1[b];[a][b]vstack,fps=30[v]" \
      -map "[v]" -map 1:a? -t 4 -c:v libx264 -crf 18 reels/work/before_after.mp4
    ```
    （左右にするなら各 `540:1920` にして `hstack`）
  - **切り替える**: 前のクリップ→後のクリップを `"transition":{"type":"wipeleft","duration":0.5}` でワイプし、ラベルを差し替える。
  ```json
  {"start":9.0,"end":13.0,"text":"BEFORE","style":"pillw","size":40,"pos_xy":[170,330]},
  {"start":9.0,"end":13.0,"text":"AFTER","style":"pill","size":40,"pos_xy":[160,1010],"tags":"\\3c&HA04FFF&"}
  ```
- **指示の例文**: 「変化の前と後を並べて見せて」

## D09 対決の比較
- **目的**: 2つを左右に割って対決させ、違いを印象づける。
- **使う場面**: 「AI編集者 vs 手作業の編集者」、商品A vs B、プランの比較。
- **実装方法**: 左右分割（`hstack`、各 540x1920）か、上下分割（D08 と同じ）。中央に「VS」バッジ（円＋文字）を pop で、両者の名前を下に。片方を勝者として明るく、もう片方を `eq` で暗くするとさらに対決感が出る。
  ```bash
  ffmpeg -y -i reels/input/left.mp4 -i reels/input/right.mp4 -filter_complex \
    "[0:v]scale=540:1920:force_original_aspect_ratio=increase,crop=540:1920,setsar=1[l];[1:v]scale=540:1920:force_original_aspect_ratio=increase,crop=540:1920,setsar=1,eq=brightness=-0.1:saturation=0.6[r];[l][r]hstack,fps=30[v]" \
    -map "[v]" -map 0:a? -t 4 -c:v libx264 -crf 18 reels/work/versus.mp4
  ```
  ```json
  {"start":0.2,"end":4.0,"raw":true,"style":"telop","layer":1,"text":"{\\an5\\pos(540,900)\\p1\\bord5\\3c&HFFFFFF&\\1c&HB52B5B&\\shad0\\fscx0\\fscy0\\t(0,200,\\fscx100\\fscy100)}m 70 0 b 109 0 140 31 140 70 b 140 109 109 140 70 140 b 31 140 0 109 0 70 b 0 31 31 0 70 0{\\p0}"},
  {"start":0.3,"end":4.0,"text":"VS","size":64,"pos_xy":[540,900],"layer":2,"anim":"pop","tags":"\\bord0"},
  {"start":0.3,"end":4.0,"text":"AI編集者","style":"pill","size":38,"pos_xy":[270,1440]},
  {"start":0.3,"end":4.0,"text":"手作業の編集者","style":"pillw","size":38,"pos_xy":[810,1440]}
  ```
- **指示の例文**: 「2つを左右に割って比べて」

## D10 事例を並べる舞台
- **目的**: 実績・事例の写真を舞台に3枚並べ、「こんなに成果が出ている」を見せる。
- **使う場面**: 受講生の成果、制作実績、お客様の声、商品ラインナップ。
- **実装方法**: `graphics.py stage` で、写真を1枚ずつ増やした画像（`--upto 1,2,3`）を作り、話に合わせて順に重ねる。背景は暗くした映像か card.png。写真・名前は**使ってよいものかユーザーに確認**する。
  ```bash
  for k in 1 2 3; do python3 .claude/skills/reel-telop/scripts/graphics.py stage -o reels/work/gfx/stage_$k.png --title "受講生の成果" --photos reels/input/case1.jpg,reels/input/case2.jpg,reels/input/case3.jpg --labels "月5万円,月20万円,独立" --upto $k; done
  ```
  ```json
  "overlays": [{"src":"gfx/stage_1.png","start":14.0,"duration":0.8},
               {"src":"gfx/stage_2.png","start":14.8,"duration":0.8},
               {"src":"gfx/stage_3.png","start":15.6,"duration":2.4}]
  ```
- **指示の例文**: 「事例の写真を3枚並べて紹介して」

## D11 地名テロップ
- **目的**: 場所の名前を上品に出し、映画やドキュメンタリーのような空気を作る。
- **使う場面**: 旅・ロケ・店舗紹介の最初のカット、場面転換。
- **実装方法**: 小さい都道府県名＋大きい地名（できれば明朝体）を、細い線と一緒に字間が詰まる動き（`spread`）でゆっくり出す。フチは細く・影は薄く。
  ```json
  {"start":0.5,"end":4.0,"text":"大阪府","size":34,"pos_xy":[760,520],"font":"IPAMincho","tags":"\\bord2\\fsp6\\fad(400,400)"},
  {"start":0.6,"end":4.0,"text":"大阪市","size":96,"pos_xy":[760,620],"font":"IPAMincho","anim":"spread","tags":"\\bord2\\shad2\\4a&H80&"},
  {"start":0.8,"end":4.0,"raw":true,"style":"telop","text":"{\\an7\\pos(620,690)\\p1\\bord0\\shad0\\1c&HFFFFFF&\\clip(620,688,620,700)\\t(0,500,0.5,\\clip(620,688,900,700))}m 0 0 l 280 0 280 3 0 3{\\p0}"}
  ```
  明朝体がなければ `apt-get install -y fonts-ipafont-mincho`（02-design.md 冒頭）。
- **指示の例文**: 「場所の名前を上品に出して」

## D12 警告テープ
- **目的**: 黄色と黒のテープで画面を囲み、「注意！」を強く伝える。
- **使う場面**: 失敗例・NG例・よくある間違い（「AIに丸投げは危険」）、注意喚起。
- **実装方法**: `graphics.py tape` の透過PNGを重ね、中央に黄×黒の警告テロップ。テープが出る瞬間に軽く画面を揺らす（03-motion.md 061）か、警告音。
  ```bash
  python3 .claude/skills/reel-telop/scripts/graphics.py tape -o reels/work/gfx/tape.png --text "CAUTION 注意"
  ```
  ```json
  "overlays": [{"src":"gfx/tape.png","start":18.0,"duration":3.0}]
  ```
  ```json
  {"start":18.0,"end":21.0,"text":"AIに丸投げは危険","style":"pillw","size":70,"pos_xy":[540,1300],"tags":"\\1c&H00D4FF&\\3c&H111111&\\fscx250\\fscy250\\t(0,120,\\fscx100\\fscy100)"}
  ```
- **指示の例文**: 「注意を黄色と黒のテープで囲んで」

## D13 怪しい空気
- **目的**: 画面を暗くして赤い文字で不穏な空気を作り、続きを見たくさせる。
- **使う場面**: 「そんなの怪しすぎる…」「実は裏がある」、ミステリー・暴露・注意喚起の前振り。
- **実装方法**: クリップを暗く・彩度低く・周辺減光、赤い文字をにじませて（`\blur`）ゆっくり出す（タイプライターかブラーイン）。低い持続音や心音の効果音を足すとよい。
  ```json
  {"src":"../input/a.mp4","in":20.0,"out":23.0,"eq":{"brightness":-0.15,"saturation":0.4,"contrast":1.15},"vf":"vignette=angle=1.0,colorbalance=rs=0.08:bs=0.04"}
  ```
  ```json
  {"start":0.4,"end":3.0,"text":"そんなの怪しすぎる…","pos_xy":[540,1250],"color":"#D81E2C","anim":"typewriter","type_speed":0.12,"tags":"\\3c&H000000&\\bord3\\blur2\\shad4\\4c&H00008A&\\4a&H60&"}
  ```
- **指示の例文**: 「画面を暗くして赤文字で不穏にして」

## D14 監視カメラ風
- **目的**: 白黒の録画画面にして、裏話・のぞき見・ドキュメンタリー感を出す。
- **使う場面**: 裏話、作業風景、「実は…」の回想、過去の失敗談。
- **実装方法**: クリップを白黒＋コントラスト＋ノイズ＋走査線、上に「REC●（点滅）」「CAM 01」、下に日時。日時は1秒ごとに進める。
  ```json
  {"src":"../input/a.mp4","in":30.0,"out":34.0,"vf":"hue=s=0,eq=contrast=1.25:brightness=-0.03,noise=alls=18:allf=t,drawgrid=w=iw:h=4:t=1:c=black@0.25,vignette=angle=0.8"}
  ```
  ```python
  import json, datetime
  st, en = 12.0, 16.0                               # この区間の完成動画上の時刻
  t0 = datetime.datetime(2026, 10, 31, 23, 58, 9)   # 表示する日時（演出用の架空の時刻と明記できる値に）
  items = [{"start": st, "end": en, "text": "REC", "size": 44, "pos_xy": [190, 320], "an": 4, "tags": "\\bord2"},
           {"start": st, "end": en, "raw": True, "style": "telop",
            "text": "{\\an5\\pos(160,320)\\p1\\bord0\\shad0\\1c&H0000FF&" + "".join("\\t(%d,%d,\\alpha&HFF&)\\t(%d,%d,\\alpha&H00&)" % (k*1000+500, k*1000+520, k*1000+1000, k*1000+1020) for k in range(int(en-st))) + "}m 14 0 b 22 0 28 6 28 14 b 28 22 22 28 14 28 b 6 28 0 22 0 14 b 0 6 6 0 14 0{\\p0}"},
           {"start": st, "end": en, "text": "CAM 01", "size": 40, "pos_xy": [890, 320], "an": 6, "tags": "\\bord2"}]
  for k in range(int(en - st)):
      ts = (t0 + datetime.timedelta(seconds=k)).strftime("%Y/%m/%d %H:%M:%S")
      items.append({"start": st + k, "end": min(st + k + 1, en), "text": ts, "size": 38, "pos_xy": [130, 1460], "an": 4, "tags": "\\bord2", "anim": "none", "wrap": 0})
  json.dump({"items": items}, open("reels/work/cctv.json", "w", encoding="utf-8"), ensure_ascii=False)
  ```
- **指示の例文**: 「裏話を白黒の録画画面にして」

## D15 グリッチ・ノイズ
- **目的**: 画面を乱して空気を一変させる（場面転換・衝撃・デジタル感）。
- **使う場面**: 話題の急転換、衝撃の事実の直前、テック系のオープニング。0.2〜0.5秒を1本に1〜3回。
- **実装方法**: 全体の `look.vf` に、色ずれ＋ノイズ＋（必要なら）モザイクを短い区間だけかける。切り替え自体を `pixelize` トランジションにしてもよい。効果音はノイズ音（`sfx.py` の whoosh を短く、または砂嵐）。
  ```json
  "look": {"vf": [
    "rgbashift=rh=16:bh=-16:gv=6:enable='between(t,12.0,12.35)'",
    "noise=alls=45:allf=t:enable='between(t,12.0,12.35)'",
    "eq=brightness=0.06:contrast=1.4:enable='between(t,12.1,12.2)'"
  ]}
  ```
  ```json
  {"src":"../input/b.mp4","in":0,"out":3,"transition":{"type":"pixelize","duration":0.4}}
  ```
  文字のグリッチは 03-motion.md の 068。
- **指示の例文**: 「画面を乱して空気を変えて」

## D16 ぼかし切り替え
- **目的**: 前の場面をぼかして次の場面へつなぎ、やわらかく時間や場所を移す。
- **使う場面**: 回想、時間経過、場所の移動、エモい・上品な動画のカット間。
- **実装方法**: トランジションを `hblur`（ぼかしながら切り替え）にする。もっと強くぼかしたいときは、前のクリップの最後と次のクリップの最初に `gblur` を短くかけて `dissolve` でつなぐ。
  ```json
  {"src":"../input/b.mp4","in":0,"out":4,"transition":{"type":"hblur","duration":0.5}}
  ```
  ```json
  {"src":"../input/a.mp4","in":0,"out":3.0,"vf":"gblur=sigma=25:enable='gte(t,2.6)'"},
  {"src":"../input/b.mp4","in":0,"out":4.0,"vf":"gblur=sigma=25:enable='lte(t,0.35)'","transition":{"type":"dissolve","duration":0.4}}
  ```
  （`vf` の t はクリップの頭からの秒。上は3秒のクリップの最後0.4秒をぼかす）
- **指示の例文**: 「場面をぼかしてつないで」
