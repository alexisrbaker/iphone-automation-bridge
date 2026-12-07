$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'IceScreenTouch'
if ($env:ICESCREENTOUCH_DATA_DIR) { $root = $env:ICESCREENTOUCH_DATA_DIR }
if (Get-Process IceScreenTouch -ErrorAction SilentlyContinue) {
    throw 'Exit IceScreenTouch from the notification area first. Closing its window may leave it running.'
}
New-Item -ItemType Directory -Force -Path $root | Out-Null
$file = Join-Path $root 'settings.json'
if (Test-Path $file) {
    Copy-Item $file "$file.backup-$(Get-Date -Format yyyyMMdd-HHmmss)"
    $settings = Get-Content $file -Raw | ConvertFrom-Json
} else { $settings = [pscustomobject]@{} }
$settings | Add-Member -NotePropertyName apiEnabled -NotePropertyValue $true -Force
$settings | Add-Member -NotePropertyName apiPort -NotePropertyValue 47821 -Force
$json = $settings | ConvertTo-Json -Depth 50
[IO.File]::WriteAllText("$file.tmp",$json,[Text.UTF8Encoding]::new($false))
Move-Item "$file.tmp" $file -Force
Write-Host 'API enabled in settings. Existing receiver and Bluetooth settings preserved.'
Write-Host 'Bluetooth adapter diagnostics:'
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName,InstanceId | Format-Table -AutoSize
Get-Service bthserv -ErrorAction SilentlyContinue | Format-Table Status,Name
Write-Host 'Reopen IceScreenTouch. No pairing records were changed.'
