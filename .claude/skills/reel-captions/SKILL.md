---
name: reel-captions
description: 縦型リール用の日本語テロップ・字幕を作る。手書きのテロップ定義(JSON)やSRT、または音声の自動文字起こし(faster-whisper)から、フック用の大見出し・通常テロップ・強調・座布団(背景ボックス)付きテロップをASS字幕として生成し、ポップ/フェードのアニメーションを付ける。「テロップを入れて」「字幕を付けて」「文字起こし」「キャプション」「見出しテキスト」と言われたときに使う。Use for Japanese subtitles / text overlays on Instagram Reels, TikTok, Shorts.
---

# reel-captions — テロップ・字幕

> パスはリポジトリ（作業ディレクトリ）のルートからの相対パス。素材は `reels/input/`、作業ファイルは `reels/work/`、完成品は `reels/output/` に置く（`mkdir -p reels/{input,work,output}`）。

出力した `.ass` は `reel-edit` のプランの `"captions"` に指定して焼き込む。

**テロップの文面・改行・表示時間は `telop` スキルの「必ず守るルール（001–025）」に従い、仕上げ前に必ず点検する**:
```bash
python3 .claude/skills/telop/scripts/check_captions.py reels/work/captions.json
```
演出（色・動き・役割別テロップ）を選ぶときも `telop` スキルの目次から選ぶ。

## 1. テロップの元データを用意する（喋りがある動画は自動文字起こしが既定）
ユーザーはテロップを手で打ちたくない。**音声がある動画では、何も言われなくても自動文字起こし → Claudeが校正 → 焼き込み まで一気に行う**。

### 自動文字起こし（既定）
1. まずBGMなし・テロップなしで編集し、下書き動画を書き出す（カット・速度変更後の動画に対して起こすと時刻がずれない）。
2. 文字起こし:
   ```bash
   python3 -c "import faster_whisper" 2>/dev/null || pip install -q faster-whisper
   python3 .claude/skills/reel-captions/scripts/transcribe.py reels/output/draft.mp4 -o reels/work/captions.json
   ```
   - 精度を上げたいとき: `--model medium`（遅いが正確）。固有名詞が多いとき: `--prompt "ジム、プロテイン、筋トレ。"` のように表記のヒントを渡す。
   - 初回はモデル(約500MB)を Hugging Face から取得する（環境のネットワーク許可済み: huggingface.co, us.aws.cdn.hf.co, cas-server.xethub.hf.co ほか）。拒否されたら、ブロックされたホスト名をユーザーに伝える。
3. **Claude自身が `captions.json` を校正する**（ユーザーに直させない）:
   - 同音異義の誤変換を文脈で直す（例: 「5部でできる」→「5分でできる」）。数字は半角に統一。
   - フィラー（えー、あのー）を削除し、意味の切れ目で分割・結合して1枚12〜14文字以内に。
   - 冒頭の一言は `"style": "hook"`、キーワードは `"style": "emphasis"` に変えてメリハリをつける。
   - 自信のない箇所だけユーザーに「この単語で合っていますか？」と確認する。
4. ASS生成 → プランの `captions` に指定して再書き出し（BGMもここで足す）。

### その他の入力
- **台本・説明文をもらった場合**: その文章をテロップ単位に分割し、時刻は文字起こし結果に合わせるか、喋りがなければカット割りに合わせて Claude が割り振る。
- **SRTがある**: そのまま `make_ass.py subs.srt -o out.ass --style telop`。
- **JSONを手書き**: 形式は `scripts/make_ass.py` 冒頭のコメント参照。時刻は完成動画の時間軸（秒）。

## 2. ASSを生成
```bash
python3 .claude/skills/reel-captions/scripts/make_ass.py reels/work/captions.json -o reels/work/captions.ass
```

## スタイル
| style | 用途 | 既定位置 | 既定アニメ |
|---|---|---|---|
| `hook` | 冒頭1〜3秒の大見出し（黄・太縁） | 上 | pop |
| `telop` | 通常の話し言葉テロップ（白・黒縁） | 下 | fade |
| `emphasis` | キーワード強調（赤・白縁） | 中央 | pop |
| `box` | 座布団付き（半透明黒背景） | 下 | fade |
| `small` | 注釈・出典 | 下 | fade |
| `pill` | 白文字×ピンクの箱（STEP番号・ラベル） | 下 | bounce |
| `pillw` | 濃灰文字×白い箱 | 下 | bounce |
| `label` | 細縁の小見出し | 下 | fade |

アニメ: `pop` / `bounce` / `unfold` / `spread` / `typewriter`（1文字ずつ、`type_speed`）/ `fade` / `none`。
図形（脈打つ丸 `ring`、進行バー `progress`）と、**顔を避ける自動配置**は `reel-effects` スキルを参照。

**縦書き**: `{"vertical": true, "x": 列の中心, "y": 列の上端, "fs": 文字サイズ, "wrap": 0}`（1項目＝1列）。@付きフォント＋回転で縦組みにするので「ー」「？」も縦向きになる。半角英字は横倒しになるので「ＡＩ」のように全角にする。右から左へ列を増やすときは、列の間隔を fs×1.3 程度に。 参考リールによくある「箱付きの縦書き」は `style` を `box`（半透明の黒い箱＋白文字）や `pillw`（白い箱＋黒文字）にするだけでよい（箱も一緒に回転する）。箱の下に小さい助詞を付けるときは別項目で `y = 箱の列の y + 文字数×0.68×fs + 28`、`fs` は 0.76倍。
各項目で `"pos": "top|center|bottom"`、`"marginv": 下からpx`、`"top": 上からpx`、`"anim"`、`"color": "#RRGGBB"`、`"wrap": 文字数` を上書きできる。改行は `\n`。

## リールのテロップ設計ルール
- **セーフゾーン**: 1080x1920 のうち、上 ~250px（ユーザー名等）・下 ~420px（キャプション・音源表示）・右 ~140px（いいね等ボタン）はUIに隠れる。既定位置はこれを避けてある。
- 1枚のテロップは **12〜14文字×2行まで**。1枚の表示は最低0.8秒。
- 冒頭のフックは**1秒以内に表示**し、結論・ベネフィット・問いかけのどれかにする。
- 強調は1画面1か所まで。色を増やしすぎない。
- フォントは既定で IPAGothic。太いゴシックがほしい場合、ユーザーがフォント(.ttf/.otf)を用意すれば `~/.fonts/` に置いて `fc-cache -f` し、`--font "フォント名"` で指定できる（`fc-list :lang=ja` で名前確認）。

## 確認
焼き込み後、テロップが出ている時刻のフレームを書き出して Read で目視確認する:
```bash
ffmpeg -y -v error -ss 1.0 -i out.mp4 -frames:v 1 reels/work/check.jpg
```
