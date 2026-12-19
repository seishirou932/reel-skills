---
name: reel-effects
description: リールにエフェクトを加える。顔を自動検出してテロップが顔にかからない位置へ配置、パンチイン(寄りズーム)、目元などへの焦点ズーム、白フラッシュ/ズーム系トランジション、グロー(ふんわり光る美肌感)・暖色・シャープの画づくり、指先やポイントを示す脈打つ丸、進行バー、1文字ずつ出るテロップ・弾むテロップ、透過キラキラ素材、効果音(シュッ・ポン・キラーン)の自作と配置。「エフェクトを足して」「もっと凝った編集に」「顔にテロップがかからないように」「キラキラ」「効果音」「メリハリ」と言われたときに使う。reel-edit / reel-captions と組み合わせて使う。
---

# reel-effects — エフェクト・演出

> パスはリポジトリのルートからの相対パス。作業は `reels/` 以下で行う。

## 前提ツール
```bash
python3 -c "import cv2" 2>/dev/null || pip install -q "opencv-python-headless<5"   # 顔検出 (5.x は顔検出器が同梱されないので 4.x)
```

## 手順（エフェクト版を作る流れ）
1. **下書き**: `reel-edit` のプランから `captions`/`look`/`overlays`/`sfx` を除いて書き出す（カット・速度・トランジション・ズームは本番と同じにする）。
2. **ポイント位置の確認**: 丸を置きたい瞬間のフレームを座標グリッド付きで書き出し、Read で見て座標(1080x1920基準)を読む:
   ```bash
   ffmpeg -y -v error -ss 7.3 -i reels/output/draft.mp4 -frames:v 1 -vf "crop=1080:1080:0:120,drawgrid=w=60:h=60:t=1:c=white@0.35,drawgrid=w=300:h=300:t=3:c=yellow@0.8,scale=540:540" reels/work/grid.jpg
   ```
   上の例では表示1pxあたり2倍、y には切り抜きの120を足す。手は動くので、丸は「測った瞬間 ±0.6秒」だけ出す。
3. **テロップを顔から逃がす**:
   ```bash
   python3 .claude/skills/reel-effects/scripts/face_safe.py reels/output/draft.mp4 reels/work/captions.json -o reels/work/captions_placed.json
   ```
   同じ start/end のテキストは1ブロックとして上から順に積み、顔の下の空き（UIに隠れる下420pxは除く）に置く。入らなければ顔の上、どちらも無理なら広い方。`top`/`marginv`/`pos` を手で指定した項目は動かさない。
4. **素材を作る**:
   ```bash
   python3 .claude/skills/reel-effects/scripts/sfx.py reels/input/sfx            # 効果音一式
   python3 .claude/skills/reel-effects/scripts/sparkle.py -o reels/input/sparkle.mov --seconds 3 --region 140,250,940,1100 --burst
   ```
5. **本番プラン**に `look` / `captions`(配置済み) / `overlays` / `sfx` を足して `render.py` で書き出す。
6. **確認**: 要所のフレームを並べて Read で見る（丸が指先に乗っているか、テロップが顔にかかっていないか、キラキラが濁っていないか）。音量は -14 LUFS 前後。

## 縦書きテロップを顔の反対側に置く（左右の使い分け）
1. テロップなしの下書きを `--preview` で書き出す。
2. 顔の横位置をカットごとに出す:
   ```python
   from face_safe import detect          # .claude/skills/reel-effects/scripts
   faces = detect("draft_preview.mp4", fps=4)   # [{"t", "x0","x1","y0","y1"}] 1080x1920座標
   ```
   **Haar は誤検出が多い**（商品ポスターや背中を「顔」と判定した）。必ずカットの中ほどのコマに中央線を引いて Read で目視し、最終判断する。
3. 顔が右半分 → テロップは左（列の中心 x≈165〜300）、顔が左〜中央 → 右（x≈925 から左へ fs×1.3 間隔）。**左に置いても読み順は右→左**なので、最初の列を左グループの一番右に置く。
4. 複数カットにまたがって列を積み上げると、どこかのカットで顔に重なりやすい。顔が映るカットが続くところは「1カット1列」にして、カットごとに左右を変える（その分、1カットを文字数÷4秒以上に）。

## ロゴ風の文字タイトル（店名＋タグライン）
```bash
python3 .claude/skills/reel-effects/scripts/titlecard.py -o reels/<案件>/input/title.mov --title 店名 --sub "PREVENTION・BEAUTY・WELLNESS" \
  --seconds 2.5 --y 960 --box --title-size 160 --sub-size 44
```
背景透過の動画（フェードイン/アウト付き）を作り、`overlays` で重ねる。`--box` で白い箱（参考リールの場所テロップ風）、省略で白文字＋影。枠なしの白文字を白っぽい背景に乗せるときは `--shadow 215 --blur 12` で影を濃くし、そのカットに `"eq": {"brightness": -0.08}` を付けて少し暗くすると読める。**英語のタグラインなどロゴとして見せる文字は、テロップ（読む文字）として入れると「1秒4文字」に収まらない**（27文字で約7秒必要）ので、こちらで画像として入れる。

## エンドカード（予約・登録の案内）
```bash
python3 .claude/skills/reel-effects/scripts/endcard.py -o reels/<案件>/input/endcard.png --logo logo.jpg --logo-crop x0,y0,x1,y1 --name 店名 \
  --line1 "ご予約・ご登録：プロフィールのリンクをタップ" --line2 "お問い合わせ：メッセージより" --json reels/<案件>/work/endcard.json
```
淡いグラデーション背景＋THANK YOU FOR WATCHING＋案内の枠＋スマホ画面（ロゴ・店名・「プロフィールのリンク」「メッセージ」ボタンを強調）。実在のSNS画面は模さず、数字やアカウント名は描かない。`--json` のボタン位置に reel-captions の `ring` を置き、`sfx click` と合わせて「タップ」を見せる。

## 使えるエフェクト一覧

### クリップ単位（`clips[]` のキー）
| キー | 効果 | 例 |
|---|---|---|
| `punch_in` | 冒頭で寄った状態から素早く等倍に戻る（カットにメリハリ） | `1.15`〜`1.25` |
| `punch_duration` | パンチインの長さ(秒) | `0.3` |
| `zoom` + `zoom_focus` | 指定位置に寄る（目元アップなど）。focus は 0〜1 | `1.22`, `[0.6, 0.22]` |
| `kenburns` | ゆっくりズーム | `[1.0, 1.06]` |
| `transition` | **このクリップの直前のカット**のトランジション | `{"type":"fadewhite","duration":0.2}` |

トランジションの種類（ffmpeg xfade）: `none`(ハードカット) / `fade` / `fadewhite`(白フラッシュ) / `fadeblack` / `dissolve` / `zoomin` / `slideup` / `slideleft` / `smoothleft` / `circleopen` / `radial` / `pixelize` など。
**拍に合わせるとき**: トランジションの秒数ぶん、直前のクリップを長くする（`out` を `(小節長 + d) × speed` に）。ハードカット（none）は重ならずにそのままつながる。

### 全体の画づくり（プランの `look`）
```json
"look": {"glow": 0.22, "glow_radius": 28, "warmth": 0.035, "saturation": 1.06,
         "contrast": 1.03, "sharpen": 0.35, "vignette": 0.12, "grain": 0, "flashes": [5.85]}
```
- 美容・セルフケア系: glow 0.18〜0.25 ＋ warmth 0.03 ＋ sharpen 0.3（肌はふんわり、目元はくっきり）
- Vlog・エモ系: warmth 0.05、grain 4〜6、vignette 0.3
- `flashes`: 指定秒に白く光る（カット以外の場所で光らせたいとき）

### 重ね素材（プランの `overlays`）・効果音（`sfx`）
```json
"overlays": [{"src": "../input/sparkle.mov", "start": 14.5, "duration": 3.0, "opacity": 1.0}],
"sfx": [{"src": "../input/sfx/sfx_pop.wav", "at": 2.73, "volume": 0.3}]
```
効果音の当て方の目安: 打ち出し・ロゴの登場・山場＝`impact`（低いドンッ）、テロップ・STEP番号の登場＝`pop`、ハードカット＝`whoosh` か `swipe`（0.3秒前から）、スライド＝`swipe`、白フラッシュ/ズーム系＝`whoosh`、締め＝`sparkle`、ポイント＝`ding`。音量は 0.25〜0.35（BGMより目立ちすぎない）。

### テロップ演出（`reel-captions` の項目）
- スタイル: `pill`(白文字×ピンク箱) / `pillw`(濃灰文字×白箱) / `label` / `hook` / `telop` / `emphasis` / `box` / `small`
- アニメ: `pop` / `bounce`(弾む) / `unfold`(縦に開く) / `spread`(字間が詰まる・上品) / `typewriter`(1文字ずつ、`type_speed` 秒/字) / `fade`
- 文字色の上書き: `"color": "#FF6FA8"`
- 位置: `marginv`(下からpx) / `top`(上からpx) / `pos`
- 図形:
  - 脈打つ丸 `{"type":"ring","start","end","x","y","r":78,"width":6,"color":"#FFE3EE"}`
  - 進行バー `{"type":"progress","start":0,"end":全長,"y":1515,"height":8,"color":"#FF8FB8"}`（y はUIに隠れない 1500 前後）

## 定番レシピ: 打ち出し（冒頭1秒）を強くする・単調にしない
- 冒頭: `look.flashes: [0.04]`（白フラッシュから始まる）＋ `sfx impact` を 0.0秒 ＋ 最初のクリップに `punch_in 1.15, punch_duration 0.6`。最初のテロップは字間が広い状態から締まって現れる（`\\fsp14\\alpha&HFF&\\t(0,700,0.5,\\fsp3\\alpha&H00&)`）。
- 切り替えを1種類にしない: 拍頭のハードカット（whoosh）→ ディゾルブ → スライド（smoothleft＋swipe）→ 白フラッシュ（fadewhite＋whoosh）…と変化をつけ、ところどころのクリップ頭にパンチイン。落ち着いた案件でも、ディゾルブだけが続くと単調になる。
- 効果音は BGM より小さく（0.12〜0.38）、締めは sparkle で余韻。
- **落ち着いた案件では、切り替えごとの効果音は「いらない」と言われやすい**。テロップが出る瞬間に合わせた控えめな sparkle（0.12〜0.2）だけが好評だった（店舗紹介 v10→v11）。まずはテロップに合わせた効果音から入れる。
- パンチインは横長のロゴ・看板を画面の端で切ることがある。ロゴのカットには使わない（またはロゴが収まる倍率か確認する）。

## 定番レシピ: 美容ハウツー（3ステップ）
- 冒頭: `pill`「3 STEP」＋`hook`(spread) のタイトル、punch_in 1.18、`pop` 音
- 各STEP: `pill` の番号(bounce)＋`telop` の説明(typewriter)、指先に `ring`、カット頭に punch_in
- 寄りカット: `zoom` 1.2〜1.25 ＋ `zoom_focus` で目元へ
- STEP間: `fadewhite` 0.2 / `zoomin` 0.3 ＋ `whoosh`
- 締め: `fadewhite` 0.35 → 笑顔 ＋ `sparkle.py --burst` ＋ `sparkle` 音 ＋「保存して…」
- 全体: `look` を美容系設定、`progress` バー

## 注意
- Instagram のリンクはログイン必須で中身を取得できない。参考リールに合わせたいときは、ユーザーに**画面収録した動画**をアップロードしてもらい `reel-analyze` で分析する（映像・音声は流用しない）。
- 丸の座標・テロップ配置は**完成と同じタイムラインの下書き**で決める（ズームやパンチインで顔の位置が変わるため）。
