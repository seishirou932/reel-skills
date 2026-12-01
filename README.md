# reel-skills

Instagramリール / TikTok / YouTubeショート向けの縦型動画を、Claude Code で編集するためのスキル集です。
このリポジトリを選んでセッションを始めると、`.claude/skills/` のスキルが自動で読み込まれます。

## スキル
| スキル | 内容 |
|---|---|
| `reel-analyze` | 参考リール・素材を分析（尺、カット点、平均ショット長、ラウドネス、サムネ一覧）して編集設計図を作る |
| `reel-edit` | JSONの編集プランから 1080x1920 の動画を書き出す（トリミング、縦切り抜き、ぼかし背景、ズーム、速度、トランジション、色調整、アフレコ、BGMダッキング、-14 LUFS）。著作権フリーBGMの自動作曲（pop / lofi / cinematic）とビート同期カットも |
| `reel-captions` | 自動文字起こし（faster-whisper）→ 校正 → 日本語テロップ（フック・通常・強調・座布団）をASSで焼き込み |
| `reel-effects` | 顔を避けるテロップ配置、パンチイン・焦点ズーム、トランジション、グロー等の画づくり、脈打つ丸・進行バー、キラキラ素材、効果音 |
| `reel-telop` | テロップ技法100選（読みやすさ・デザイン・動き・種類）と動画演出16選の辞典。各技法の目的・使う場面・実装方法・指示の例文。演出集の作り方と、図解・ボード等の画像を作る `graphics.py` |

## 使い方
素材を `reels/input/` にアップロードして「この素材でリールを作って」と頼むだけです。

## 必要なもの
- ffmpeg（libass付き）、Python 3、日本語フォント（IPAGothic など）
- 必要に応じて自動で入れるもの: `faster-whisper`（文字起こし）、`librosa`（ビート検出）、`pyopenjtalk-plus`（サンプル用の合成ナレーション）
- 文字起こしモデルの初回ダウンロードに Hugging Face への接続が必要  
  （huggingface.co, us.aws.cdn.hf.co, cas-server.xethub.hf.co, cas-bridge.xethub.hf.co ほか）

## サンプル
- `samples/bgm/` … 自作の著作権フリーBGM 3曲（各24秒、-14 LUFS）
- `samples/plans/` … 3パターンの編集プラン
  - `A_pop.json` テンポ系ハウツー（ナレーション＋自動テロップ＋2拍ごとのカット）
  - `B_lofi.json` Vlog/ルーティン（1小節ごと＋フェード＋座布団テロップ）
  - `C_cinematic.json` メッセージ系（ディゾルブ＋曲の盛り上がりで大見出し）
- `samples/make_assets.sh` でダミー素材を作ってから `render.py` で再現できます。
