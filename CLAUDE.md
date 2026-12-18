# reel-skills

Instagram リールなど縦型動画を編集するリポジトリ。スキルは `.claude/skills/` にある。

## 作業を始める前に
- **`docs/production-log.md` を読む**。過去の案件で使ったスキル・設定・判断が残っている。似た案件（例: 店舗紹介）はそのプランを流用する。
- テロップは必ず `telop` スキルの「必ず守るルール（001–025）」に従い、`check_captions.py` で ERROR 0 にしてから書き出す。
- 明朝体（高級感のあるテロップ）を使うときは、フォントが入っているか `fc-list :lang=ja` で確認し、無ければ `apt-get install -y -q fonts-morisawa-bizud-mincho fonts-noto-cjk-extra` で入れる（BIZ UDP明朝・Noto Serif CJK JP）。有償フォント（テロップ明朝など）はユーザーからファイルをもらう。

## 素材の受け取り
1. Google Drive コネクタでフォルダを探して一覧とサイズを確認する。
2. **10MB以下**のファイルは `download_file_content` で取得できる（`tool-results/` に保存されるのでコピーする）。
3. **10MBを超える**ファイルはコネクタでは取得できない。ユーザーに Drive からフォルダごと zip でダウンロードしてチャットに添付してもらう（`/mnt/user-data/uploads/` に届く）。zip は新しい空フォルダに展開する。
4. 案件ごとに `reels/<案件名>/{input,work,output}` を作る（`reels/` は git 管理外。ユーザーの素材や完成動画をコミットしない）。

## 作り終えたら
- **`docs/production-log.md` に追記する**: 素材、使ったスキル（順番）、主な設定、構成表、学び。
- 繰り返し使えそうなプランは `.claude/skills/reel-edit/templates/` にテンプレートとして残す。
