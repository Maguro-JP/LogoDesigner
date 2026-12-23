# CHANGELOG

## v1.2.2 — 2026-12-24

- AtelIer の拡張に「キャンバスに置く」を足した。作ったロゴが、一番上の新しいレイヤーに入る。前はファイルに保存して読み込み直すしかなかった（AtelIer 0.1.513 から）。

## v1.2.1 — 2026-12-24

- 三角形のマークで、イニシャルが三角の外へはみ出す問題と、幾何学スタイルの丸が三角の外に出る問題を直した（Python / JS 両方）。例の「AtelIer」で 110 画素、幅の広い「Mega Works」で 4,413 画素はみ出していたのが 0 になった。
- AtelIer の中にあったロゴ・スタンプの部品を、この拡張（`atelier_extension/logo_designer/atelier_parts/`）へ移した。AtelIer 0.1.512 から、この拡張を入れると「ロゴ・スタンプ」のメニューが今までと同じに働く。
- README の「AtelIer に同梱」の説明を、今の入れ方に直した。

## v1.2.0 — 2026-12-06

- SVG 保存のフォールバックを直した：サーバーが検証エラー（400）を返した場合はその理由を表示して保存せず、ブラウザ内で作った SVG へ切り替えるのはサーバーへ接続できなかった場合だけにした（`index.html`）。
- ブラウザ側にも Python 版と同じ検証（`validateSpec`）を入れ、プレビュー・SVG / PNG / JSON 保存・SVG コピーの全てで共有するようにした。未知の shape / style / layout や不正な色・サイズは、ブラウザ単体でも弾く。
- 数値の丸めを Python 版と JS 版で統一した（0.5 切り上げ）。同じ仕様でサーバー版とブラウザ版の SVG が 0.01 ずれることがあった。
- 形「バッジ」×スタイル「幾何学」で内円が見えなくなる問題を直した（内円の色をメイン色にした。Python / JS 両方）。
- イニシャルのキャメルケース処理（例：AtelIer → AI）を、AtelIer 同梱版から本体へ取り込んだ（Python / JS 両方）。
- 既定値を `logo_core.DEFAULTS` に一本化し、`validate_spec` が参照するようにした。
- `update()` でプレビュー描画と localStorage 保存を分け、保存に失敗しても「プレビューを作れませんでした」と誤表示しないようにした。
- サーバーはエラー応答（4xx / 5xx）だけを標準エラーへ記録するようにした（従来は全て無記録）。
- 拡張（`atelier_extension/`）：`logo_core` の読み込みで壊れた候補があっても次の候補を試すようにし、ダイアログが開けない場合は理由をダイアログで知らせるようにした。プレビューの SVG が不正な場合はその旨を表示する。`install.ps1` は配置先を作り直してから入れ、配置後に必要なファイルがあるか検証するようにした。
- 版番号の置き場として `VERSION` と `pyproject.toml` を追加し、CHANGELOG と一致するかを試験で確かめるようにした。
- 試験を追加：`test_regressions.py`（上記の回帰）、`test_index_html.py`（JS 版の検証・生成と Python 版との一致）、`test_server.py`（サーバーの HTTP 応答）、`test_version.py`（版番号の一致）。拡張の manifest 照合は PySide6 が無い環境でも動くように分けた。

## v1.1.0 — 2026-11-27

- AtelIer の拡張を追加（`atelier_extension/`）。AtelIer の拡張の置き場に入れると、「ロゴデザイン」のメニューからロゴを作るダイアログが開き、プレビューを見ながら SVG / PNG で保存できる。生成は `logo_core.py` をそのまま使う。
- `atelier_extension/install.ps1` を追加：拡張一式と `logo_core.py` を `C:\ProgramData\AtelIer\extensions\LogoDesigner\` へ入れる。
- `test_extension.py` を追加：拡張の形、ダイアログの生成、本体の置き場読み込み（load_dropins）での登録のテスト。

## v1.0.0 — 2026-11-24

- LogoDesigner の最初のリリース。
- `logo_core.py` を追加：仕様 `logodesigner.logo.v1` の検証・正規化、イニシャル生成、SVG 生成（6 種類の形、4 種類のスタイル、4 種類のレイアウト）。
- `server.py` を追加：localhost（127.0.0.1:8767）専用サーバー。`POST /api/logo?format=svg` で SVG を返す。
- `index.html` を追加：日本語のシングルページ UI。ライブプレビュー、プリセット、SVG / PNG / JSON 保存、SVG コピー、localStorage への設定保存。
- `test_logo_core.py` を追加：検証・イニシャル・SVG 生成のテスト。
- `docs/logo-core.md`、`docs/integration.md`、`AGENTS.md`、`.gitignore` を追加。
