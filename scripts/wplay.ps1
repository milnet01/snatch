# Windows smoke test for the bundled player, run on a Windows
# machine. Setup: copy a built snatch.exe to C:\snatch-test, then run this
# script from PowerShell.
#
# It kills any running snatch and mpv first, so close your own copies before
# running it. It then starts snatch.exe for 30 seconds, finds the _MEI* folder
# PyInstaller unpacked for this run, reports whether the bundled mpv, qjs,
# yt-dlp and ffmpeg are present and run, and tries to play one YouTube video
# through the bundled mpv and yt-dlp with no window and no sound. It ends by
# killing the processes it started and deleting only its own _MEI* folder.
$ErrorActionPreference = "Continue"
Set-Location C:\snatch-test
Get-Process snatch,mpv -ErrorAction SilentlyContinue | Stop-Process -Force
# Remember which _MEI* folders exist now, so the one this run creates is the
# one that is not in this list, and only that one is ever touched.
$before = @(Get-ChildItem $env:TEMP -Filter _MEI* -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
Start-Sleep 2

$p = Start-Process -FilePath .\snatch.exe -PassThru
Start-Sleep -Seconds 30
if ($p.HasExited) { Write-Output ("EXITED code=" + $p.ExitCode); exit 1 }
Write-Output "STARTUP: OK"

$mei = Get-ChildItem $env:TEMP -Filter _MEI* -Directory -ErrorAction SilentlyContinue |
       Where-Object { $before -notcontains $_.FullName -and
                      # A stopped yt-dlp.exe leaves a _MEI* folder with no bin.
                      (Test-Path (Join-Path $_.FullName "bin")) } |
       Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($null -eq $mei) {
  Write-Output "NO _MEI folder found for this run"
  Get-Process snatch,mpv -ErrorAction SilentlyContinue | Stop-Process -Force
  exit 1
}
$bin = Join-Path $mei.FullName "bin"
Write-Output "--- bundled tools ---"
foreach ($rel in @("mpv\mpv.exe","qjs.exe","yt-dlp.exe","ffmpeg.exe")) {
  $path = Join-Path $bin $rel
  if (-not (Test-Path $path)) { Write-Output ("{0,-14} MISSING" -f $rel); continue }
  if ($rel -like "*yt-dlp*") { $a="--version" } elseif ($rel -like "*mpv*") { $a="--version" } else { $a="-version" }
  Write-Output ("{0,-14} -> {1}" -f $rel, (& $path $a 2>&1 | Select-Object -First 1))
}

Write-Output "--- REAL PLAYBACK TEST: bundled mpv + bundled yt-dlp ---"
$mpv = Join-Path $bin "mpv\mpv.exe"
$ytdlp = Join-Path $bin "yt-dlp.exe"
$out = & $mpv --no-config --vo=null --ao=null --frames=1 "--script-opts=ytdl_hook-ytdl_path=$ytdlp" -- "https://www.youtube.com/watch?v=CwI42wfyvw8" 2>&1 | Out-String
if ($out -match "Errors when loading file") { Write-Output "PLAYBACK: FAILED" ; ($out -split "`n" | Select-String -Pattern "error|403" | Select-Object -First 3) }
elseif ($out -match "AV: ") { Write-Output "PLAYBACK: PLAYS" }
else { Write-Output "PLAYBACK: unclear"; ($out -split "`n" | Select-Object -Last 4) }

Get-Process snatch,mpv -ErrorAction SilentlyContinue | Stop-Process -Force
# Only this run's own folder: the bootloader cannot clean it up after a forced kill.
Start-Sleep 2
Remove-Item -Recurse -Force -LiteralPath $mei.FullName -ErrorAction SilentlyContinue
