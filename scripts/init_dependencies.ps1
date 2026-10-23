# Script PowerShell chạy tái tạo toàn bộ dependencies GitOps trong Database
$pythonExe = "C:\Users\ASUS\miniconda3\envs\rpa_env\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$scriptPath = Join-Path $PSScriptRoot "init_dependencies.py"
Write-Host "🚀 Đang chạy script tái tạo Mục lục Phụ thuộc GitOps..." -ForegroundColor Cyan
& $pythonExe $scriptPath
