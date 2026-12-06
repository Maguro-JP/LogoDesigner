# LogoDesigner の AtelIer 拡張を、拡張の置き場へ入れる
# 置き場: C:\ProgramData\AtelIer\extensions\LogoDesigner\（本体の load_dropins が読む）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dst = Join-Path $env:ProgramData "AtelIer\extensions\LogoDesigner"
# 旧版のファイルが残り続けないよう、配置先は毎回作り直す
if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item (Join-Path $PSScriptRoot "*") $dst -Recurse -Force
Copy-Item (Join-Path $root "logo_core.py") $dst -Force
# 配置後の検証: 拡張の入口と核が揃っていなければ失敗として知らせる
foreach ($name in @("extension.json", "logo_core.py", "logo_designer\extension.py")) {
    if (-not (Test-Path (Join-Path $dst $name))) {
        throw "配置に失敗しました: $name が $dst にありません"
    }
}
Write-Host "LogoDesigner 拡張を $dst に入れました。AtelIer を起動すると「ロゴデザイン」のメニューが出ます。"
