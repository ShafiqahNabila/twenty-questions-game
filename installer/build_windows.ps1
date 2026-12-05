param(
    [string]$Version = "1.0.0",
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "1/4 Building the page (nuxt generate)"
Push-Location frontend
npm ci
if ($LASTEXITCODE) { throw "npm ci failed" }
npm run generate
if ($LASTEXITCODE) { throw "nuxt generate failed" }
Pop-Location

Write-Host "2/4 Preparing Python"
& $Python -m venv build\venv
& build\venv\Scripts\python.exe -m pip install --upgrade pip
& build\venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller==6.13.0
if ($LASTEXITCODE) { throw "pip install failed" }
& build\venv\Scripts\python.exe installer\make_icon.py build\icons

Write-Host "3/4 Bundling the game (PyInstaller)"
& build\venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller installer\twenty.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }

Write-Host "4/4 Making the installer (Inno Setup)"
$Iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php (or: choco install innosetup)" }
& $Iscc "/DAppVersion=$Version" "/DSourceDir=$Root\dist\TwentyQuestions" "/DIconFile=$Root\build\icons\twenty-questions.ico" "/O$Root\dist" installer\windows.iss
if ($LASTEXITCODE) { throw "Inno Setup failed" }
Write-Host "Done: dist\TwentyQuestions-Setup-$Version.exe"
