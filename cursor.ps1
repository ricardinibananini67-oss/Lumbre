param([Parameter(Mandatory=$true)][int]$OwnerId, [switch]$Check)
$ErrorActionPreference = 'Stop'
$owner = Get-Process -Id $OwnerId -ErrorAction Stop
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class LumbreOverlay {
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr h, int i, int style);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr z, int x,int y,int w,int height,uint flags);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetWindowDisplayAffinity(IntPtr h, uint affinity);
}
'@
[void][LumbreOverlay]::SetProcessDPIAware()
# Only the owner writes events. No global mouse hook or cursor polling.
$reader = [IO.StreamReader]::new([Console]::OpenStandardInput(), [Text.Encoding]::ASCII)
$xml = [xml]@'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
    Title="Lumbre" Width="136" Height="136" WindowStyle="None"
    ResizeMode="NoResize" Background="Transparent" AllowsTransparency="True"
    Focusable="False" ShowInTaskbar="False" ShowActivated="False" Topmost="True">
 <Canvas IsHitTestVisible="False">
  <Ellipse Width="136" Height="136">
   <Ellipse.Fill>
    <RadialGradientBrush>
     <GradientStop Color="#99FF770A" Offset="0"/>
     <GradientStop Color="#60FF7C0B" Offset=".28"/>
     <GradientStop Color="#1EFF7F10" Offset=".66"/>
     <GradientStop Color="#00FF830D" Offset="1"/>
    </RadialGradientBrush>
   </Ellipse.Fill>
  </Ellipse>
  <Ellipse Name="Pulse" Width="32" Height="32" Canvas.Left="52" Canvas.Top="52"
      Stroke="#AEFFAE55" StrokeThickness="1.5"/>
  <Path Canvas.Left="59" Canvas.Top="59" Fill="#141419" Stroke="#FFFDF6"
      StrokeThickness="2" StrokeLineJoin="Round"
      Data="M 0,0 Q 1,-1 3,0 L 20,6 Q 24,8 20,10 L 13,13 10,20 Q 8,24 6,20 L 0,3 Q -1,1 0,0 Z"/>
 </Canvas>
</Window>
'@
$window = [Windows.Markup.XamlReader]::Load([Xml.XmlNodeReader]::new($xml))
$ring = $window.FindName('Pulse')
if ($Check) {
    if ($window.ShowActivated -or $window.Focusable -or !$ring) { throw 'Indicador no válido.' }
    $reader.Dispose()
    'Lumbre: indicador validado sin mostrarlo.'
    exit 0
}
$helper = [Windows.Interop.WindowInteropHelper]::new($window)
$handle = $helper.EnsureHandle()
$style = [LumbreOverlay]::GetWindowLong($handle, -20)
$flags = 0x080000A0 # no activate, transparent, tool window
[void][LumbreOverlay]::SetWindowLong($handle, -20, ($style -bor $flags))
if (([LumbreOverlay]::GetWindowLong($handle, -20) -band $flags) -ne $flags) { exit 1 }
[void][LumbreOverlay]::SetWindowDisplayAffinity($handle, 0x11)
$clock = [Diagnostics.Stopwatch]::StartNew()
$script:lastEvent = -1000
$script:pending = $reader.ReadLineAsync()
$timer = [Windows.Threading.DispatcherTimer]::new()
$timer.Interval = [TimeSpan]::FromMilliseconds(32)
$app = [Windows.Application]::new()
$timer.Add_Tick({
    try {
        if ($owner.HasExited) { $app.Shutdown(); return }
        while ($script:pending.IsCompleted) {
            $line = $script:pending.GetAwaiter().GetResult()
            if ($null -eq $line) { $app.Shutdown(); return }
            $script:pending = $reader.ReadLineAsync()
            if ($line -notmatch '^(-?\d{1,6}) (-?\d{1,6}) ([01])$') { continue }
            $px = [int]$Matches[1]
            $py = [int]$Matches[2]
            $ring.Visibility = if ($Matches[3] -eq '1') { 'Visible' } else { 'Hidden' }
            $script:lastEvent = $clock.ElapsedMilliseconds
            $window.Opacity = 0
            if (!$window.IsVisible) { $window.Show() }
            $scale = [Windows.Media.VisualTreeHelper]::GetDpi($window)
            $left = [int]($px - 59 * $scale.DpiScaleX)
            $top = [int]($py - 59 * $scale.DpiScaleY)
            [void][LumbreOverlay]::SetWindowPos($handle, [IntPtr](-1), $left, $top, 0, 0, 0x11)
        }
        $age = $clock.ElapsedMilliseconds - $script:lastEvent
        if ($age -ge 900) {
            if ($window.IsVisible) { $window.Hide() }
        } else {
            $window.Opacity = [Math]::Min(1.0, (900-$age)/360.0)
            $ring.Opacity = [Math]::Max(0.0, 1-$age/340.0)
        }
    } catch { $app.Shutdown(1) }
})
$timer.Start()
[Console]::Out.WriteLine('OK')
[Console]::Out.Flush()
try { [void]$app.Run() } finally { $timer.Stop(); $reader.Dispose(); $owner.Dispose() }
