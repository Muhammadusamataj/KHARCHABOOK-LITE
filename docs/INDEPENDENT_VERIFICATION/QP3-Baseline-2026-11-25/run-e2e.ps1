param(
  [Parameter(Mandatory=$true)][string[]]$Tests,
  [Parameter(Mandatory=$true)][string]$Repo,
  [Parameter(Mandatory=$true)][string]$Root
)

$ErrorActionPreference = 'Stop'
$env:TEMP = Join-Path $Root 'temp'
$env:TMP = Join-Path $Root 'temp'
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null

$playwright = 'J:/KharchaBook_Dev/QA/sandbox-tools/playwright/package'
$nodeExe = 'J:/KharchaBook_Dev/QA/sandbox-tools/playwright/node.exe'
$port = 18810
Push-Location $Repo

foreach ($test in $Tests) {
  $name = [System.IO.Path]::GetFileNameWithoutExtension($test)
  $testHome = Join-Path $Root ("home-e2e-$name")
  $downloads = Join-Path $testHome 'saved-files'
  $evidence = Join-Path $Root ("evidence/e2e-$name")
  if (Test-Path $testHome) { Remove-Item -Recurse -Force $testHome }
  New-Item -ItemType Directory -Force -Path $testHome, $downloads, $evidence | Out-Null

  $env:KHARCHABOOK_HOME = $testHome
  $env:KHARCHABOOK_DOWNLOADS = $downloads
  $env:KHARCHABOOK_PORT = [string]$port
  $server = Start-Process -FilePath (Get-Command python).Source `
    -ArgumentList 'app.py', '--server' `
    -WorkingDirectory (Join-Path $Repo 'windows') `
    -PassThru -WindowStyle Hidden

  $ready = $false
  for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 500
    try {
      $response = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$port/health" -TimeoutSec 2
      if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
  }
  if (-not $ready) {
    Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    throw "Server did not become ready for $name"
  }

  $env:QP_DISPOSABLE = '1'
  $env:QP_URL = "http://127.0.0.1:$port"
  $env:QP_EXPECT_DB = (Join-Path $testHome 'kharchabook.sqlite3')
  $env:QP_EVIDENCE_DIR = $evidence
  $env:QP_IMAGES = $evidence
  $env:QP_PLAYWRIGHT = $playwright
  $env:QP_RECEIPT = 'windows/packaging/sandbox/receipt.png'

  $log = Join-Path $Root "evidence/e2e-$name.log"
  try {
    & $nodeExe (Join-Path $Repo "windows/tests/$test") 2>&1 | Tee-Object -FilePath $log
    $exit = $LASTEXITCODE
    "E2E_${name}_EXIT=$exit" | Tee-Object -FilePath "$log.exit"
    if ($exit -ne 0) { throw "E2E $name failed with exit $exit" }
  } finally {
    Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
  }
  $port++
}
Pop-Location
