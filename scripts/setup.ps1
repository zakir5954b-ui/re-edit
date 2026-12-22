param(
    [switch]$WithOcr,
    [switch]$WithAsr,
    [switch]$LinkSkill
)

$ErrorActionPreference = "Stop"
$SkillRoot = Split-Path -Parent $PSScriptRoot
$MotionDir = Join-Path $PSScriptRoot "motion"

Write-Host "== re-edit setup (Windows) ==" -ForegroundColor Cyan
Write-Host "Skill root: $SkillRoot"

# 1. Check Python >= 3.10
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Error "Python 3.10+ is required. Run: winget install Python.Python.3.12"
}
$pyVer = & python -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"
Write-Host "Python: $pyVer ($($py.Source))"

# 2. Install Python dependencies + rea-video
$extras = @()
if ($WithOcr) { $extras += "ocr" }
if ($WithAsr) { $extras += "asr" }
$extraSpec = if ($extras.Count -gt 0) { "[" + ($extras -join ",") + "]" } else { "" }

Write-Host "Installing core Python deps (numpy, opencv-python-headless)..." -ForegroundColor Yellow
& python -m pip install --upgrade "numpy>=1.24,<3" "opencv-python-headless>=4.8,<5"

Write-Host "Installing rea-video$extraSpec from GitHub..." -ForegroundColor Yellow
& python -m pip install "rea-video$extraSpec @ git+https://github.com/JuneYaooo/rea-video"

# Resolve opencv-python vs opencv-python-headless collision on Python <= 3.12
$isLt313 = & python -c "import sys; print(int(sys.version_info < (3,13)))"
if ($WithOcr -and $isLt313 -eq "1") {
    Write-Host "Ensuring opencv-python-headless wins over opencv-python..." -ForegroundColor Yellow
    & python -m pip uninstall -y opencv-python 2>$null | Out-Null
    & python -m pip install --force-reinstall --no-deps "opencv-python-headless>=4.8,<5"
}

# 3. Check ffmpeg
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Warning "ffmpeg not found on PATH. Install with: winget install Gyan.FFmpeg (then reopen terminal)."
}

# 4. Install Bun motion deps + Playwright Chromium
if (-not (Get-Command bun -ErrorAction SilentlyContinue)) {
    Write-Warning "Bun not found. Install with: powershell -c `"irm bun.sh/install.ps1 | iex`""
} else {
    Push-Location $MotionDir
    try {
        Write-Host "Installing motion engine deps (bun install)..." -ForegroundColor Yellow
        & bun install
        Write-Host "Checking Playwright Chromium..." -ForegroundColor Yellow
        $chk = & bun -e 'const {chromium}=await import("playwright"); const b=await chromium.launch(); await b.close(); console.log("ok")' 2>$null
        if ($LASTEXITCODE -ne 0) {
            & bunx playwright install chromium
        }
    } finally {
        Pop-Location
    }
}

# 5. Optional skill junction linking (no admin rights required)
if ($LinkSkill) {
    $targets = @(
        (Join-Path $HOME ".claude\skills"),
        (Join-Path $HOME ".codex\skills"),
        (Join-Path $HOME ".gemini\config\skills"),
        (Join-Path $HOME ".agents\skills")
    )
    foreach ($dir in $targets) {
        if (Test-Path $dir) {
            $link = Join-Path $dir "re-edit"
            if (-not (Test-Path $link)) {
                New-Item -ItemType Junction -Path $link -Target $SkillRoot | Out-Null
                Write-Host "Linked skill: $link -> $SkillRoot" -ForegroundColor Green
            } else {
                Write-Host "Already exists: $link"
            }
        }
    }
}

Write-Host "`nRunning re-edit doctor..." -ForegroundColor Cyan
& python (Join-Path $PSScriptRoot "re_edit.py") doctor
