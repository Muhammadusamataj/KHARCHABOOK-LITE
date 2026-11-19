$ErrorActionPreference='Stop'
$env:KB_UNSIGNED_TEST='1'
try {
  & C:\KB-Test-Input\playwright\node.exe C:\KB-Test-Input\verify.cjs 2>&1 | Set-Content -LiteralPath C:\KB-Test-Output\test.log
  if($LASTEXITCODE -ne 0){throw "Candidate check exited $LASTEXITCODE"}
  Set-Content -LiteralPath C:\KB-Test-Output\result.txt -Value PASS
} catch {
  $_ | Out-String | Add-Content -LiteralPath C:\KB-Test-Output\test.log
  Set-Content -LiteralPath C:\KB-Test-Output\result.txt -Value FAIL
}
shutdown /s /t 5
