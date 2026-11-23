param(
  [Parameter(Mandatory = $true)][string]$SyntheticRoot,
  [string]$HomeOverride = $env:KHARCHABOOK_HOME,
  [switch]$ApprovedTempException,
  [switch]$DeviceContext,
  [switch]$SigningContext
)

# Read-only fail-closed guard for disposable KharchaBook test roots.
# It never opens file contents, follows junctions, touches live data, or changes state.
$ErrorActionPreference = 'Stop'

function Normalize-Path([string]$value) {
  if ([string]::IsNullOrWhiteSpace($value)) { return '' }
  $text = $value.Trim().Replace('/', '\')
  while ($text.EndsWith('\') -and $text -notmatch '^[A-Za-z]:\\$') {
    $text = $text.Substring(0, $text.Length - 1)
  }
  return $text.ToLowerInvariant()
}

function Test-Overlap([string]$candidate, [string]$forbidden) {
  $c = Normalize-Path $candidate
  $f = Normalize-Path $forbidden
  if (-not $c -or -not $f) { return $false }
  return ($c -eq $f -or $c.StartsWith($f + '\'))
}

function Stop-Guard([string]$reason) {
  Write-Output ('GUARD=FAIL reason=' + $reason)
  exit 1
}

$forbidden = @(
  'I:\KharchaBook_Data',
  'C:\Users\abc\KharchaBookLite',
  'I:\KharchaBook Lite',
  'C:\Users\abc\AppData\Local\KharchaBookLite',
  'C:\Users\abc\AppData\Roaming\KharchaBookLite',
  'C:\Users\abc\AppData\Local\Programs\KharchaBook Lite',
  'J:\KharchaBook_Backups',
  'I:\kharchabook-release-signing-key.pem',
  'J:\KharchaBook_Keys\android'
)

try {
  $rootRaw = $SyntheticRoot
  $rootFull = [IO.Path]::GetFullPath($rootRaw.Replace('/', '\'))
  $rootNorm = Normalize-Path $rootFull

  # String-level rejection happens before any metadata call on a forbidden path.
  foreach ($bad in $forbidden) {
    if ((Test-Overlap $rootRaw $bad) -or (Test-Overlap $rootFull $bad)) {
      Stop-Guard ('FORBIDDEN_ROOT overlap=' + $bad)
    }
  }

  $item = Get-Item -LiteralPath $rootFull -Force -ErrorAction SilentlyContinue
  if ($null -eq $item) { Stop-Guard 'MISSING_ROOT' }
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    Stop-Guard 'ROOT_REPARSE_FORBIDDEN'
  }

  $onJ = $rootNorm.StartsWith('j:\')
  $approvedTemp = Normalize-Path 'C:\Users\abc\AppData\Local\Temp\opencode'
  $onApprovedTemp = ($rootNorm -eq $approvedTemp) -or $rootNorm.StartsWith($approvedTemp + '\')
  if (-not $onJ -and -not ($ApprovedTempException -and $onApprovedTemp)) {
    Stop-Guard 'DRIVE_CHECK root must be on J: or an explicit approved temp exception'
  }

  if ([string]::IsNullOrWhiteSpace($HomeOverride)) {
    Stop-Guard 'HOME_OVERRIDE_MISSING set KHARCHABOOK_HOME to the owned disposable root'
  }
  $homeFull = [IO.Path]::GetFullPath($HomeOverride.Replace('/', '\'))
  foreach ($bad in $forbidden) {
    if ((Test-Overlap $HomeOverride $bad) -or (Test-Overlap $homeFull $bad)) {
      Stop-Guard ('FORBIDDEN_HOME overlap=' + $bad)
    }
  }
  if (-not (Test-Overlap $homeFull $rootFull)) {
    Stop-Guard 'HOME_ROOT_MISMATCH home must equal or sit under the disposable root'
  }

  if ($DeviceContext) { Stop-Guard 'DEVICE_CONTEXT_FORBIDDEN use owner-approved device flow only' }
  if ($SigningContext) { Stop-Guard 'SIGNING_CONTEXT_FORBIDDEN signing keys stay outside tests' }

  Write-Output ('ROOT=' + $rootFull)
  Write-Output ('OVERLAP=NONE')
  Write-Output ('REPARSE_CHECK=PASS')
  Write-Output ('DRIVE_CHECK=PASS')
  Write-Output ('HOME_OVERRIDE=' + $homeFull)
  Write-Output ('DEVICE_CONTEXT=DISALLOWED')
  Write-Output ('SIGNING_CONTEXT=DISALLOWED')
  Write-Output 'GUARD=PASS'
  exit 0
}
catch {
  Write-Output ('GUARD=FAIL reason=EXCEPTION ' + $_.Exception.Message)
  exit 1
}
