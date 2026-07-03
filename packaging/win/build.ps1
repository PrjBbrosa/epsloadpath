<#
.SYNOPSIS
    EPSloadPath Windows 一键打包脚本（PyInstaller onedir，独立桌面窗口）。
.DESCRIPTION
    在仓库内建/复用 .venv-build 虚拟环境，安装依赖与 pyinstaller，
    从 pyproject.toml 读取版本注入 exe 版本信息，产出 dist\EPSWorkbench\。
    日常代码更新后重跑本脚本即可，脚本本身通常无需修改。
.PARAMETER Clean
    删除 build/dist/.venv-build 全量重建。
.PARAMETER Zip
    额外把产物压缩为 dist\EPSWorkbench-<version>.zip。
.PARAMETER NoVenv
    使用当前 Python 环境，不建独立 venv。
.EXAMPLE
    .\build.ps1
    .\build.ps1 -Clean -Zip
#>
[CmdletBinding()]
param(
    [switch]$Clean,
    [switch]$Zip,
    [switch]$NoVenv
)

$ErrorActionPreference = 'Stop'

# --- 路径定位 ---
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir '..\..')
$SpecFile = Join-Path $ScriptDir 'eps_workbench.spec'
$VersionTemplate = Join-Path $ScriptDir 'file_version_info.txt'
$PyProject = Join-Path $RepoRoot 'pyproject.toml'
$VenvDir = Join-Path $RepoRoot '.venv-build'
$BuildDir = Join-Path $RepoRoot 'build'
$DistDir = Join-Path $RepoRoot 'dist'

Write-Host '==> EPSloadPath Windows 打包开始' -ForegroundColor Cyan
Set-Location $RepoRoot

# --- 读取版本号 ---
$versionLine = Select-String -Path $PyProject -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
if (-not $versionLine) { throw '未能从 pyproject.toml 读取 version' }
$Version = $versionLine.Matches[0].Groups[1].Value
Write-Host "==> 版本: $Version" -ForegroundColor Cyan

# --- Clean ---
if ($Clean) {
    Write-Host '==> 清理 build/dist/.venv-build' -ForegroundColor Yellow
    foreach ($d in @($BuildDir, $DistDir, $VenvDir)) {
        if (Test-Path $d) { Remove-Item -Recurse -Force $d }
    }
}

# --- Python 环境 ---
if ($NoVenv) {
    $Py = 'python'
} else {
    if (-not (Test-Path $VenvDir)) {
        Write-Host '==> 创建构建虚拟环境 .venv-build' -ForegroundColor Cyan
        python -m venv $VenvDir
    }
    $Py = Join-Path $VenvDir 'Scripts\python.exe'
}

# --- 安装依赖 ---
Write-Host '==> 安装项目依赖与 pyinstaller' -ForegroundColor Cyan
& $Py -m pip install --upgrade pip
& $Py -m pip install $RepoRoot
& $Py -m pip install pyinstaller pywebview

# --- 注入版本信息 ---
$VersionTuple = ($Version.Split('.') + @('0', '0', '0', '0'))[0..3] -join ', '
$VersionInfoOut = Join-Path $ScriptDir 'file_version_info.generated.txt'
(Get-Content $VersionTemplate -Raw) `
    -replace '__VERSION_TUPLE__', $VersionTuple `
    -replace '__VERSION_STR__', $Version |
    Set-Content -Path $VersionInfoOut -Encoding UTF8

# --- PyInstaller ---
Write-Host '==> 运行 PyInstaller' -ForegroundColor Cyan
& $Py -m PyInstaller --noconfirm --clean `
    --distpath $DistDir --workpath $BuildDir `
    $SpecFile

$ExePath = Join-Path $DistDir 'EPSWorkbench\EPSWorkbench.exe'
if (-not (Test-Path $ExePath)) { throw "打包失败：未找到 $ExePath" }
Write-Host "==> 产物: $ExePath" -ForegroundColor Green

# --- 可选 zip ---
if ($Zip) {
    $ZipPath = Join-Path $DistDir "EPSWorkbench-$Version.zip"
    if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
    Write-Host "==> 压缩 $ZipPath" -ForegroundColor Cyan
    Compress-Archive -Path (Join-Path $DistDir 'EPSWorkbench\*') -DestinationPath $ZipPath
    Write-Host "==> zip 完成: $ZipPath" -ForegroundColor Green
}

Write-Host '==> 打包完成' -ForegroundColor Green
