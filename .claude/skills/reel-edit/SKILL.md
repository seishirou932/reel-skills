---
name: reel-edit
description: Instagramリール/TikTok/YouTubeショート向けの縦型動画(1080x1920・30fps)をffmpegで編集・書き出しする。素材のトリミング、並べ替え、横動画の縦切り抜き・ぼかし背景、ズーム/Ken Burns、速度変更、写真の動画化、トランジション、色調整、BGM追加と声に合わせた自動ダッキング、ビート同期カット、テロップ焼き込み、-14 LUFSへの音量調整までをJSONの編集プランで一括処理する。「リールを作って」「動画を編集」「カットして繋げて」「BGMを付けて」「縦型にして」と言われたときに使う。
---

# reel-edit — リール動画の編集・書き出し

> パスはリポジトリ（作業ディレクトリ）のルートからの相対パス。素材は `reels/input/`、作業ファイルは `reels/work/`、完成品は `reels/output/` に置く（`mkdir -p reels/{input,work,output}`）。

## 全体の流れ
1. **素材を受け取る** — ユーザーに `reels/input/` へアップロードしてもらう（SNSのURLからは取得できない前提）。
2. **分析** — 参考リールがあれば `reel-analyze` で設計図を作る。素材も同じスクリプトで中身とカット点を確認し、`frames/` を Read で見て使う区間を決める。
3. **BGMを決める**
   - ユーザーの音源がない／権利が心配なときは、**著作権フリーのオリジナル曲をその場で作曲**する:
     ```bash
     python3 .claude/skills/reel-edit/scripts/gen_bgm.py pop -o reels/input/bgm.mp3 --seconds 24
     ```
     | style | 雰囲気 | 既定BPM | 向いている動画 |
     |---|---|---|---|
     | `pop` | 明るい4つ打ち | 124 | ハウツー、テンポ系、Before/After |
     | `lofi` | チル、エレピ、レコードノイズ | 82 | Vlog、カフェ、日常、ルーティン |
     | `cinematic` | ピアノ＋ストリングス、後半で盛り上がる | 84 | ストーリー、感動、メッセージ系 |
     | `chic` | 落ち着き＋引き込み。ハーフタイムの柔らかいビート、マリンバ/ベル風のシンコペーションのフレーズ、9thコード、サブベース | 112 | 上質なサロン・ブランド紹介。「落ち着いているけど飽きない」と言われたら |
     `--bpm` でテンポ、`--seed` でドラムの細部を変えられる。`chic` は `--marks groove=12.33,break=30.53,outro=35.33` で展開（ビートが入る・抜ける・着地）を動画の場面に合わせる。**曲を差し替えるときはカットを合わせた BPM のまま雰囲気を変える**とカット・テロップを動かさずに済む。同名の `.json` に BPM と小節頭の時刻が出る。cinematic は「全体の約半分の小節」で盛り上がる（ドロップ）ので、`bgm.start` をずらしてドロップ位置を見せ場に合わせる。
4. **ビート同期**:
   ```bash
   pip install -q librosa   # 未インストールなら
   python3 .claude/skills/reel-edit/scripts/beats.py reels/input/bgm.mp3 --start 0 --length 15 --every 2
   ```
   - gen_bgm.py の曲は `.json` の正確なBPMで拍を出す。他の曲でBPMが倍・半分・2/3に誤検出されたら `--bpm 124` のように指定する（拍位置はキックに合わせて自動調整）。
   - 出てきた「各クリップの長さ」に合わせて各クリップの `in`/`out`（÷`speed`）を決める。
   - トランジションを使うときは、最後以外の各クリップを「拍の長さ + トランジション秒数」にすると、切り替わりが拍の頭から始まる。
   - 喋りがある場合は、声の区切り（文字起こしの時刻）を優先し、その近くの拍でカットする。
4. **編集プランを書く** — `templates/plan.example.json` をコピーして `reels/work/plan.json` に作る。パスはプランファイルからの相対パス。
5. **プレビュー** — `--preview` で 540x960 を素早く出し、要所のフレームを Read で確認:
   ```bash
   python3 .claude/skills/reel-edit/scripts/render.py reels/work/plan.json --preview
   ffmpeg -y -v error -ss 0.5 -i reels/output/reel_v1_preview.mp4 -frames:v 1 reels/work/f.jpg
   ```
6. **本番書き出し** — `--preview` なしで実行。**映像と音声のストリーム長を確認する**（`ffprobe -v error -show_entries stream=codec_type,duration -of compact out.mp4`。映像だけ短いならトランジションのつなぎで途切れている）。`reel-analyze` で完成品を分析し、尺・1080x1920・ラウドネス(-14 LUFS前後)を確認してから SendUserFile でユーザーに渡す。
7. 修正依頼はプランを編集して再書き出し（`reel_v2.mp4` のようにバージョンを上げる）。

## プランの項目
トップレベル:
| キー | 説明 | 既定 |
|---|---|---|
| `output` | 出力パス | `output.mp4` |
| `fps` | フレームレート | 30 |
| `loudness` | 目標ラウドネス(LUFS) | -14 |
| `transition` | `{"type": "none"|"fade"|"slideleft"|"slideup"|"circleopen"|"wipeleft"|"dissolve"…, "duration": 秒}` ※ffmpeg xfade の種類 | none |
| `bgm` | `{"src", "start"(曲の開始秒), "volume"(0.15〜0.35), "duck"(声に合わせて下げる), "fade_in", "fade_out"}` | なし |
| `voice_volume` | 素材音声の音量 | 1.0 |
| `voiceover` | アフレコ/ナレーション音声 `{"src", "start"(秒), "volume"}`。BGMのダッキングにも効く。AI音声は `tts.py` で作る（下の「AIナレーション」） | なし |
| `captions` | ASSファイルのパス、または `reel-captions` 形式の `{"items": [...]}` を直接 | なし |
| `look` | 全体の画づくり（グロー・暖色・彩度・シャープ・周辺減光・粒子・フラッシュ）。詳細は `reel-effects` | なし |
| `overlays` | 透過素材の重ね（キラキラ等）`[{"src","start","duration","opacity"}]` | なし |
| `sfx` | 効果音 `[{"src","at","volume"}]` | なし |

クリップ (`clips[]`):
| キー | 説明 |
|---|---|
| `src` | 動画 or 画像(jpg/png) |
| `in` / `out` | 使う区間(秒、元素材の時間) |
| `duration` | 画像のときの表示秒数 |
| `speed` | 再生速度（0.5=スロー、1.5〜2=早送り。音声もピッチ維持で追従） |
| `fit` | `cover`(既定:画面いっぱいに切り抜き) / `blur`(横動画をぼかし背景つきで全体表示) / `contain`(黒帯) |
| `focus_x` | cover時の切り抜き横位置 0.0(左)〜1.0(右)。人物が端にいる横動画で使う |
| `zoom` | 固定ズーム倍率 (1.1 など。パンチインに) |
| `kenburns` | `[開始倍率, 終了倍率]` ゆっくりズーム。写真や静かなショットに |
| `eq` | 色調整 `{"brightness":0.03,"contrast":1.08,"saturation":1.15}` |
| `hflip` | 左右反転 |
| `mute` / `volume` | 素材音声の消音 / 音量 |
| `punch_in` / `punch_duration` | 冒頭で寄って素早く等倍に戻る（例 1.18 / 0.3秒） |
| `zoom_focus` | `zoom`・`kenburns`・`punch_in` の中心 `[x, y]`（0〜1）。目元へ寄るなら `[0.5, 0.25]` 付近 |
| `transition` | このクリップ直前のカットだけトランジションを変える `{"type","duration"}` |

エフェクトを足すとき（パンチイン、白フラッシュ、グロー、指先の丸、キラキラ、効果音、顔を避けるテロップ）は **`reel-effects` スキル**の手順に従う。

## AIナレーション（自動音声）
`scripts/tts.py` でセリフごとに読み上げ音声を作り、指定の秒位置に並べた1本のトラックにする。プランの `voiceover` に入り、BGM は自動で下がる（duck）。
- **APIキーは環境のネットワークシークレットに置く**（コードやチャットにキーを書かない）。プロキシがヘッダーを付けるので、スクリプトはキーを持たない。
  | provider | ホスト | ヘッダー | 既定の声 |
  |---|---|---|---|
  | `elevenlabs` | `api.elevenlabs.io` | `xi-api-key` | なし（`--list-voices` で voice_id を選ぶ） |
  | `google` | `texttospeech.googleapis.com` | `X-Goog-Api-Key` | `ja-JP-Neural2-B`（女性・落ち着き） |
  | `sbv2` | **キー不要・いちばん自然**（Style-Bert-VITS2 JP-Extra を CPU で） | なし | `koharune-ami`（小春音アミ）。他に amitaro / jvnv-F1-jp / jvnv-F2-jp。**公開時にクレジット表記が必要** |
  | `kokoro` | **キー不要**（このコンテナの CPU で動く） | なし | `jf_alpha`。落ち着いた女性は `jf_gongitsune`（低め・ゆっくり）。クレジット不要だが機械っぽい |
  | `draft` | なし | なし | 文字数から長さを見積もった無音。キーなしで尺とプランを確認 |
  ユーザーが環境設定に手で入れたシークレットは **新しいセッションから** 効く。
- **キー不要で自然な声 = sbv2（Style-Bert-VITS2）**: 「AI感のない声」を求められたらこれ。
  - 準備: `tts.py --setup-sbv2`（uv で Python 3.11 の専用環境 `~/.cache/reel-tts/sbv2-venv` を作り、style-bert-vits2・**torch 2.5.1**（2.6以降は `torch.jit.script` が無く動かない）・transformers<4.47・numpy<2・setuptools<70（pyopenjtalk が pkg_resources を使う）を入れ、BERT `ku-nlp/deberta-v2-large-japanese-char-wwm` とモデルを Hugging Face から取る。合計約8GB・数分）。合成は `scripts/sbv2_synth.py` を専用環境で呼ぶ（モデル読み込み約20秒、1セリフ数秒）。
  - narration.json に `"provider": "sbv2", "voice": "koharune-ami", "sbv2": {style, sdp_ratio, noise, length, pitch_scale, intonation_scale, assist_text, assist_text_weight}`。落ち着いた語りの設定: `ノーマル`・sdp 0.3・noise 0.55・length 1.12・pitch 0.96・intonation 1.1・assist_text「落ち着いて、やさしく語りかけるように話します。」0.4。
  - **アクセント**: pyopenjtalk の推定がずれる語はセリフの `"accent": {"語": "HL…"}`（モーラごとに H/L。長音・ン・ッも1モーラ。ビューティー=4、プロフィール=5）。効いた例: ボディ=HL（ポリ/ボリ と聞こえるのが直った）、店舗=HLL・以上=HLL。ずれた数だと warn が出る。
  - **テイク選び**: SBV2 は毎回少しずつ違う声になり、語頭の子音（ご・ボ・ビュ）が弱くなるテイクがある。`"takes": 5`（セリフごとにも指定可）で複数作り、whisper の聞き取りが台本に一番近いテイクを自動で採用する。難しいセリフは 12 本など増やす。
  - 語頭の「ご予約」は弱くなりやすい → 「**ぜひ、**ご予約は…」のように前に一語置くと安定（来店を促す言葉にもなる）。
  - 仕上げ（polish、sbv2 では既定で有効）: 低域カット・軽いコンプ・200Hz 少し持ち上げ・7kHz 付近の金属的な響きを抑え・ごく短い部屋鳴り。録音したナレーションに近い質感にする。
  - **ライセンス**: 小春音アミ / あみたろ は「あみたろの声素材工房」の規約（クレジット表記必須、本人の声として扱わない、年齢制限・政治宗教・誹謗中傷に使わない）。JVNV は CC BY-SA 4.0（クレジット必須）。tts.py が最後にクレジット文を表示するので、**投稿文やプロフィールに入れるよう依頼主に伝える**。商用の可否は依頼主が規約を確認する。
- **キー不要の kokoro**: Kokoro-82M（Apache-2.0、商用可・クレジット不要）を onnxruntime で動かす。初回に `tts.py --setup-kokoro`（kokoro-onnx・misaki・fugashi を入れ、unidic-lite は新しい setuptools でビルドできないのでソースから辞書だけ置き、モデル約350MBを GitHub から取る）。1セリフ2〜4秒で作れる。
  - 女性の声4種の比較（同じ文）: alpha 272Hz・速め／**gongitsune 237Hz・ゆっくり（落ち着き）**／nezumi 249Hz・抑揚大／tebukuro 348Hz・高め。
  - **読みの確認は whisper で聞き取らせる**（faster-whisper に ffmpeg で 16kHz の配列を渡す。`av` 経由は今の環境でエラー）。同音異義（以上→異常、頭皮→逃避）は問題なし。
  - 読みが途切れる語は `say` に音素を直接書く: `"say": "[ph]… kaɕika."`（misaki が「可視化」を `kaɕi ka` と区切るため）。音素は `python3 -c "from misaki import ja; print(ja.JAG2P()('文'))"` で確認して直す。数字は `say` を漢数字に（3000→三千）。
  - 前のセリフの語尾と次のセリフの頭が詰まると聞き違えやすいので、セリフ間は 0.3秒以上空ける。
- **手順**:
  ```bash
  python3 .claude/skills/reel-edit/scripts/tts.py --list-voices --provider elevenlabs   # 声を選ぶ
  python3 .claude/skills/reel-edit/scripts/tts.py reels/<案件>/work/narration.json --provider draft -o reels/<案件>/work/narration.wav   # 尺の確認
  python3 .claude/skills/reel-edit/scripts/tts.py reels/<案件>/work/narration.json -o reels/<案件>/work/narration.wav \
      --report reels/<案件>/work/narration_report.json --patch-plan reels/<案件>/work/plan_v7.json reels/<案件>/work/plan_v8.json
  ```
  `--patch-plan` は元プランに `voiceover` を足し、BGM を `duck: true`・音量 0.4（`bgm_volume`）にして、出力名に `_vo` を付けた新プランを書く。
- **ナレーション定義**: `templates/creative_vertical.narration.json` が見本。`at` は各テロップの出だしに合わせる。枠（次のセリフの `at` − `gap`、または `until`）に収まらないセリフは最大 `max_tempo`（1.15倍）まで早回しし、それでも収まらなければ「枠に収まらない」と出るので文を削る。読み間違えやすい語（ＡＩ、英字の店名、数字）は `say` に読み方（カタカナ）を書く。日本語は 1秒7.5文字前後が聞きやすい。
- 同じ文・声・設定の音声は `~/.cache/reel-tts/` に保存され、作り直しても API を再度呼ばない（料金の節約）。
- **ナレーションとテロップ**: テロップは短い要点、ナレーションは文にして補う（同じ文を読み上げるだけにしない）。効能をうたう表現は避ける。

## レシピ
- **店舗紹介**: `templates/store_tour.plan.json`（実例と設定の理由は `docs/production-log.md`）。お客さんの動線順（ロゴ → ラウンジ → カウンセリング → 廊下 → 施術室 → 商品 → ロゴで締め）、cinematic 72BPM（1小節3.33秒）で1小節ごとのカット、ほぼ等速＋ディゾルブ中心、日本語1行テロップをブラーインで、エンドカードにキラキラ（テンポを上げるなら 84BPM・1.25〜1.5倍）。

- **参考リール模倣型クリエイティブ**: `templates/creative_vertical.plan.json`。参考の構成（問いかけ→商品→施術→体験→空間→「ここで受けられる」→場所→エンドカード）に素材を当てはめ、拍頭のハードカットで全素材をモンタージュ。

**カットが多いときはクリップの境界をフレームの格子（1/30秒）にそろえる**: 各クリップは書き出し時にフレーム単位へ切り上がるので、そろえないと後半ほど映像がテロップより遅れる（27カットで約0.2秒）。境界 `round(t×30)/30` を先に決め、その差を各クリップの長さにする。

## リール編集の定石（参考動画がないときの既定）
- 尺は **7〜30秒**が基本。冒頭 **1秒以内**にフック（動き＋大見出しテロップ）。
- カットは **0.8〜2秒**ごと。BGMのビート（2拍 or 4拍）に合わせると気持ちいい。
- 同じ画角が続くときは `zoom: 1.1〜1.2` のパンチインで変化をつける。
- 最後は保存・フォローを促すテロップ（CTA）か、冒頭にループして繋がる画で終える。
- BGM は声がある場合 `volume 0.15〜0.25 + duck: true`、声がない場合 `0.6〜1.0`。
- 書き出し仕様: H.264 High / 1080x1920 / 30fps / AAC 48kHz / -14 LUFS / faststart（Instagram推奨に準拠）。

## 注意
- 著作権: 参考リールの映像・音源をそのまま使わない。BGMは gen_bgm.py の自作曲、ユーザーが権利を持つ音源、または投稿時にInstagramアプリ内の楽曲を付ける運用（その場合はBGMなしで書き出す）のどれかにする。
- 見本: `samples/plans/*.json` に3パターン（pop＝ナレーション＋自動テロップ、lofi＝Vlog、cinematic＝メッセージ系）のプランがある。新しいリールはこれを複製して作ると速い。
- `librosa` / `faster-whisper` はコンテナ再起動で消えるので、使う前に `pip install` し直す。
- エラー時は render.py が失敗した ffmpeg コマンドとログ末尾を表示する。`--keep` で中間ファイルを残せる。
