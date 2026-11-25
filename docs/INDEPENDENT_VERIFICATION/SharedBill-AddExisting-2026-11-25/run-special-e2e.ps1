# Adapted from J:\KharchaBook_Dev\tmp\opencode\kb-m09-n03-run.ps1 (P00-M09-N03 harness).
# Runs the two e2e suites that require their own loopback server/settings:
#   1. e2e_quiet_precision_critical_follow.cjs with QP_KEYS_ONLY=1 on port 18940
#   2. e2e_daily_expense_windows.cjs with KB_DAILY_DISPOSABLE=1 on port 19053
# All homes/downloads/evidence are disposable and confined to the J: root.
$ErrorActionPreference = 'Continue'
$repo = 'J:\kb-windows-combined\sharedbill-add'
$baseRoot = 'J:\KharchaBook_Dev\tmp\opencode\sharedbill-add\special-e2e'
$guard = Join-Path $repo 'docs\WORLD_CLASS_BLUEPRINT\tools\kb-path-isolation-guard.ps1'
$nodeExe = 'J:/KharchaBook_Dev/QA/sandbox-tools/playwright/node.exe'
$playwright = 'J:/KharchaBook_Dev/QA/sandbox-tools/playwright/package'
$approvedTemp = 'C:\Users\abc\AppData\Local\Temp\opencode'
New-Item -ItemType Directory -Force -Path $baseRoot, $approvedTemp | Out-Null

$cases = @(
  @{ name = 'keys'; file = 'e2e_quiet_precision_critical_follow.cjs'; port = 18940; keysOnly = $true },
  @{ name = 'saveandnew'; file = 'e2e_daily_expense_windows.cjs'; port = 19053; keysOnly = $false }
)
$results = @()

foreach ($c in $cases) {
  $testHome = Join-Path $baseRoot ($c.name + '-home')
  $testDownloads = Join-Path $testHome 'saved-files'
  $testEvidence = Join-Path $baseRoot ($c.name + '-evidence')
  New-Item -ItemType Directory -Force -Path $testHome, $testDownloads, $testEvidence | Out-Null
  Get-ChildItem -LiteralPath $testHome -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
  Get-ChildItem -LiteralPath $testEvidence -File -ErrorAction SilentlyContinue | Remove-Item -Force

  powershell -NoProfile -ExecutionPolicy Bypass -File $guard -SyntheticRoot $baseRoot -HomeOverride $testHome | Out-String | Write-Output
  $guardCode = $LASTEXITCODE
  Write-Output ('SPECIAL_' + $c.name.ToUpper() + '_GUARD_EXIT=' + $guardCode)
  if ($guardCode -ne 0) { $results += "$c.name GUARD_FAIL"; continue }

  $env:KHARCHABOOK_HOME = $testHome
  $env:KHARCHABOOK_DOWNLOADS = $testDownloads
  $env:KHARCHABOOK_PORT = "$($c.port)"
  $env:TEMP = $approvedTemp
  $env:TMP = $approvedTemp
  $srvLog = Join-Path $testHome 'server.log'
  $proc = Start-Process -FilePath 'python' -ArgumentList 'app.py','--server' -WorkingDirectory (Join-Path $repo 'windows') -PassThru -RedirectStandardOutput $srvLog -RedirectStandardError ($srvLog + '.err')
  $ready = $false
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 500
    try {
      $r = Invoke-WebRequest -Uri "http://127.0.0.1:$($c.port)/" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
      if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    if ($proc.HasExited) { break }
  }
  if (-not $ready) {
    $results += "$c.name FAIL server-not-ready"
    Write-Output "$c.name FAIL server-not-ready"
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    continue
  }

  $env:QP_DISPOSABLE = '1'
  $env:QP_URL = "http://127.0.0.1:$($c.port)"
  $env:QP_EXPECT_DB = Join-Path $testHome 'kharchabook.sqlite3'
  $env:QP_EVIDENCE_DIR = $testEvidence
  $env:QP_IMAGES = $testEvidence
  $env:QP_PLAYWRIGHT = $playwright
  $env:QP_RECEIPT = Join-Path $repo 'windows\packaging\sandbox\receipt.png'
  if ($c.keysOnly) {
    $env:QP_KEYS_ONLY = '1'
    Remove-Item Env:KB_DAILY_DISPOSABLE,KB_FIXTURE_DATE -ErrorAction SilentlyContinue
  } else {
    Remove-Item Env:QP_KEYS_ONLY -ErrorAction SilentlyContinue
    $env:KB_DAILY_DISPOSABLE = '1'
    $env:KB_FIXTURE_DATE = (Get-Date).ToString('yyyy-MM-dd')
  }

  $testLog = Join-Path $baseRoot ($c.name + '.log')
  & $nodeExe (Join-Path $repo ("windows\tests\" + $c.file)) > $testLog 2>&1
  $code = $LASTEXITCODE
  Get-Content -LiteralPath $testLog | Select-Object -Last 12 | ForEach-Object { Write-Output ('  ' + $_) }
  $status = if ($code -eq 0) { 'PASS' } else { "FAIL($code)" }
  $results += ("$($c.name) $status")
  Write-Output ('SPECIAL_' + $c.name.ToUpper() + '_EXIT=' + $code + ' ' + $status)
  Write-Output ('SPECIAL_' + $c.name.ToUpper() + '_LOG_SHA=' + (Get-FileHash -Algorithm SHA256 $testLog).Hash.ToLowerInvariant())

  Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
  Remove-Item Env:QP_DISPOSABLE,QP_URL,QP_EXPECT_DB,QP_EVIDENCE_DIR,QP_IMAGES,QP_PLAYWRIGHT,QP_RECEIPT,QP_KEYS_ONLY,KB_DAILY_DISPOSABLE,KB_FIXTURE_DATE,KHARCHABOOK_HOME,KHARCHABOOK_DOWNLOADS,KHARCHABOOK_PORT -ErrorAction SilentlyContinue
}

'E2E_SPECIAL_RESULTS: ' + ($results -join ', ') | Write-Output
'UTC_END=' + (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') | Write-Output
