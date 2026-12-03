$ts = Get-Date -Format yyyyMMdd_HHmmss
$root = (Get-Location).Path
$tmp = Join-Path $env:TEMP ("acc_" + $ts)
New-Item -ItemType Directory -Path $tmp | Out-Null
Get-ChildItem -LiteralPath $root -Force | Where-Object { $_.Name -notin @('.venv','__pycache__') } | ForEach-Object {
  if ($_.Name -eq 'data_vault') { robocopy $_.FullName (Join-Path $tmp 'data_vault') /E /XD backups /NFL /NDL /NJH /NJS | Out-Null }
  else { Copy-Item -LiteralPath $_.FullName -Destination $tmp -Recurse -Force }
}
New-Item -ItemType Directory -Force -Path (Join-Path $root 'data_vault\backups') | Out-Null
$zip = Join-Path $root ("data_vault\backups\backup_" + $ts + ".zip")
Compress-Archive -Path (Join-Path $tmp '*') -DestinationPath $zip -Force
Remove-Item $tmp -Recurse -Force
Write-Host "Backup created:" $zip
