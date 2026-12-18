---
name: reel-analyze
description: 参考リール・素材動画を分析して編集の設計図を作る。尺、縦横比、fps、カット点(シーン検出)、平均ショット長、ラウドネス(LUFS)、ショットごとのサムネとコンタクトシートを出力する。「この動画みたいに編集したい」「参考動画を分析」「素材を確認」「カット割りを調べて」と言われたとき、編集前に必ず使う。Use for analyzing reference or source videos before editing an Instagram Reel / TikTok / Shorts.
---

# reel-analyze — 参考動画・素材の分析

> パスはリポジトリ（作業ディレクトリ）のルートからの相対パス。素材は `reels/input/`、作業ファイルは `reels/work/`、完成品は `reels/output/` に置く（`mkdir -p reels/{input,work,output}`）。

## 前提
- InstagramなどのSNSはこの環境から直接取得できないことが多い（ログイン必須）。**動画ファイルはユーザーにアップロードしてもらう**。
- Google Drive の素材: コネクタで一覧を確認し、10MB以下は `download_file_content` で取得、それより大きいものはフォルダごと zip で Drive からダウンロードしてチャットに添付してもらう（手順は リポジトリ直下の `CLAUDE.md`）。
- 素材が多いときは、クリップごとに8コマの一覧（時刻入り）を作って中身を把握する:
  ```bash
  ffmpeg -y -v error -i CLIP -vf "fps=8/長さ秒,scale=-2:300,drawtext=fontfile=/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf:text='%{pts\:hms}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=8x1:padding=2" -frames:v 1 sheet.jpg
  ```
  縦素材・横素材はそれぞれまとめて縦に並べて見る（幅が違うと並べられない）。
- 他人のリールは「構成・テンポの参考」として分析するだけにし、映像・音声そのものを再利用しない。ユーザー自身の素材で同じ雰囲気を再現する。

## 手順
1. 分析を実行:
   ```bash
   python3 .claude/skills/reel-analyze/scripts/analyze.py reels/input/ref.mp4 --out reels/work/ref_analysis
   ```
   - カット検出が多すぎる/少なすぎるときは `--threshold` を調整（0.2=敏感、0.4=鈍感）。
2. `contact_sheet.jpg` と `frames/shot_*.jpg` を Read ツールで画像として見て、各ショットの内容を把握する。
3. 以下の観点で「編集設計図」を日本語でまとめてユーザーに提示する:
   - **フック**: 最初の1〜3秒で何を見せているか（テキスト、動き、結論先出し）
   - **テンポ**: 平均ショット長、ビート同期っぽいか（カット間隔が一定か）
   - **構成**: フック → 本編 → オチ/CTA の時間配分
   - **テロップ**: 位置、大きさ、色、出し方（ポップ/フェード/1語ずつ）
   - **画づくり**: ズーム、スピード変化、トランジション、色味
   - **音**: BGMの有無、ラウドネス（リールは -14 LUFS 前後が目安）
4. 設計図をもとに `reel-edit` / `reel-captions` スキル用の編集プラン(JSON)を下書きする。

## 素材の確認にも使う
ユーザー自身の素材を分析すると、使えるショットの開始/終了秒がそのまま得られる。`cuts.json` の `shots` をプランの `in`/`out` に流用できる。
