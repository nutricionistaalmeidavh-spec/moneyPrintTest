param([string]$Mode = 'shot', [int]$Seconds = 10, [string]$Out = 'frames_rustdesk', [string]$Moves = '', [string]$TypeText = '')
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class U32 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h, int x, int y, int w, int hh, bool rp);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(int f, int x, int y, int d, int e);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint f);
  public struct RECT { public int L, T, R, B; }
}
"@
[U32]::SetProcessDPIAware() | Out-Null
$p = Get-Process | Where-Object { $_.ProcessName -like 'rustdesk*' -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { Write-Output 'SEM JANELA'; exit 1 }
$h = $p.MainWindowHandle
[U32]::MoveWindow($h, 80, 60, 1000, 700, $true) | Out-Null
[U32]::ShowWindow($h, 6) | Out-Null; Start-Sleep -Milliseconds 300; [U32]::ShowWindow($h, 9) | Out-Null; [U32]::SetWindowPos($h, [IntPtr](-1), 80, 60, 1000, 700, 0x40) | Out-Null; [U32]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 700
$r = New-Object U32+RECT; [U32]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.R - $r.L; $hh = $r.B - $r.T
Write-Output "RECT $($r.L) $($r.T) $w $hh"
$enc = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$ep = New-Object System.Drawing.Imaging.EncoderParameters 1
$ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 92L
function Grab($path) {
  $bmp = New-Object System.Drawing.Bitmap $w, $hh
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
  $g.Dispose(); $bmp.Save($path, $enc, $ep); $bmp.Dispose()
}
if ($Mode -eq 'click') { $a = $Moves.Split(','); [U32]::SetCursorPos($r.L + [int]$a[0], $r.T + [int]$a[1]) | Out-Null; Start-Sleep -Milliseconds 200; [U32]::mouse_event(2,0,0,0,0); Start-Sleep -Milliseconds 60; [U32]::mouse_event(4,0,0,0,0); Start-Sleep -Milliseconds 1500; $Mode = 'shot' }
if ($Mode -eq 'shot') { Grab (Join-Path (Get-Location) 'rd_shot.jpg'); Write-Output 'SHOT OK'; exit 0 }

# gravação: movimentos "t,x,y,click" (coordenadas relativas à janela) separados por ;
$plan = @()
foreach ($m in ($Moves -split ';')) { if ($m.Trim()) { $a = $m.Split(','); $plan += ,@([double]$a[0], [int]$a[1], [int]$a[2], [int]$a[3]) } }
$dir = Join-Path (Get-Location) $Out; Remove-Item -Recurse -Force $dir -ErrorAction SilentlyContinue; New-Item -ItemType Directory $dir | Out-Null
$log = New-Object System.Collections.ArrayList
$sw = [Diagnostics.Stopwatch]::StartNew(); $i = 0; $pi = 0
$cx = $r.L + $w / 2; $cy = $r.T + $hh + 40; $fx = $cx; $fy = $cy; $tx = $cx; $ty = $cy; $segT0 = 0.0; $segDur = 0.01
while ($sw.Elapsed.TotalSeconds -lt $Seconds) {
  $t = $sw.Elapsed.TotalSeconds
  if ($pi -lt $plan.Count -and $t -ge $plan[$pi][0]) {
    $fx = $cx; $fy = $cy; $tx = $r.L + $plan[$pi][1]; $ty = $r.T + $plan[$pi][2]; $segT0 = $t; $segDur = 0.7
    if ($plan[$pi][3] -ge 1) { $script:pendingClick = $t + 0.75 }
    if ($plan[$pi][3] -eq 2) { $script:typeAt = $t + 1.2; $script:typeIdx = 0 }
    $pi++
  }
  $k = [Math]::Min(1, ($t - $segT0) / $segDur); $e = 3 * $k * $k - 2 * $k * $k * $k
  $cx = $fx + ($tx - $fx) * $e; $cy = $fy + ($ty - $fy) * $e
  [U32]::SetCursorPos([int]$cx, [int]$cy) | Out-Null
  if ($script:pendingClick -and $t -ge $script:pendingClick) { [U32]::mouse_event(2, 0, 0, 0, 0); Start-Sleep -Milliseconds 60; [U32]::mouse_event(4, 0, 0, 0, 0); $script:pendingClick = $null; $clk = 1 } else { $clk = 0 }
  if ($script:typeAt -and $t -ge $script:typeAt -and $script:typeIdx -lt $TypeText.Length) { [System.Windows.Forms.SendKeys]::SendWait([string]$TypeText[$script:typeIdx]); $script:typeIdx++ }
  $n = '{0:D5}' -f $i
  Grab (Join-Path $dir "$n.jpg")
  [void]$log.Add("$n,$([Math]::Round($t,4)),$([int]($cx - $r.L)),$([int]($cy - $r.T)),$clk")
  $i++
}
$log | Set-Content (Join-Path (Get-Location) "$Out.csv")
Write-Output "FRAMES $i em $([Math]::Round($sw.Elapsed.TotalSeconds,1))s"
