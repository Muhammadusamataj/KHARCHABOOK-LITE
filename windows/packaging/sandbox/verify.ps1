$ErrorActionPreference='Continue'
$env:KB_UNSIGNED_TEST='1'
try {
  $node = 'C:\KB-Test-Input\playwright\node.exe'
  $script = 'C:\KB-Test-Input\verify.cjs'
  $log = 'C:\KB-Test-Output\test.log'
  cmd /c "`"$node`" `"$script`" > `"$log`" 2>&1"
  if($LASTEXITCODE -ne 0){ throw "Candidate check exited $LASTEXITCODE" }
  Set-Content -LiteralPath C:\KB-Test-Output\result.txt -Value PASS
} catch {
  $_ | Out-String | Add-Content -LiteralPath C:\KB-Test-Output\test.log
  Set-Content -LiteralPath C:\KB-Test-Output\result.txt -Value FAIL
}
shutdown /s /t 5
