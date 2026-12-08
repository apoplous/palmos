# Smoke test of Palmos.exe on a real Windows machine (CI): starts, draws, writes its settings, closes.
param([string]$Exe = "Palmos.exe", [string]$Out = "results")
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$dir = Join-Path $env:RUNNER_TEMP "palmos-portable"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Copy-Item $Exe (Join-Path $dir "Palmos.exe") -Force
$log = @()
$p = Start-Process -FilePath (Join-Path $dir "Palmos.exe") -PassThru
Start-Sleep -Seconds 12
$p.Refresh()
if ($p.HasExited) { $log += "FAIL Palmos.exe exited by itself (code $($p.ExitCode))" } else { $log += "PASS Palmos.exe is running after 12 s" }
$log += "INFO window title: $($p.MainWindowTitle)"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save((Join-Path $Out "screenshot.png"), [System.Drawing.Imaging.ImageFormat]::Png)
$log += "INFO screen $($b.Width) x $($b.Height)"
if (-not $p.HasExited) {
  $null = $p.CloseMainWindow()
  if ($p.WaitForExit(15000)) { $log += "PASS closes when asked (exit code $($p.ExitCode))" } else { $log += "FAIL did not close in 15 s"; Stop-Process -Id $p.Id -Force }
}
if (Test-Path (Join-Path $dir "Palmos.ini")) { $log += "PASS Palmos.ini written next to the exe (portable)"; Copy-Item (Join-Path $dir "Palmos.ini") $Out } else { $log += "FAIL no Palmos.ini next to the exe" }
$log | Out-File -Encoding utf8 (Join-Path $Out "smoke.txt")
$log | ForEach-Object { Write-Host $_ }
