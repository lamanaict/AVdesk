# Detect all audio endpoints, displays, and input devices
# Run: powershell -NoProfile -File detect_av.ps1

Write-Host "=== AUDIO OUTPUT DEVICES ===" -ForegroundColor Cyan
Get-PnpDevice -Class "MEDIA","AudioEndpoint" -EA SilentlyContinue | Select-Object FriendlyName, Class, Status, DeviceID, Manufacturer | Format-List

Write-Host "`n=== SOUND CARDS ===" -ForegroundColor Cyan
Get-WmiObject Win32_SoundDevice | Select-Object Name, Status, Manufacturer, ProductName | Format-List

Write-Host "`n=== DISPLAYS ===" -ForegroundColor Cyan
Get-WmiObject Win32_VideoController | Select-Object Name, AdapterRAM, VideoProcessor, DriverVersion, CurrentHorizontalResolution, CurrentVerticalResolution | Format-List

Write-Host "`n=== MONITORS ===" -ForegroundColor Cyan
Get-WmiObject Win32_DesktopMonitor | Select-Object Name, ScreenHeight, ScreenWidth, DeviceID | Format-List

Write-Host "`n=== BLUETOOTH ===" -ForegroundColor Cyan
Get-PnpDevice -Class "Bluetooth" -EA SilentlyContinue | Select-Object FriendlyName, Status, DeviceID | Format-List

Write-Host "`n=== NETWORK ADAPTERS ===" -ForegroundColor Cyan
Get-NetAdapter -EA SilentlyContinue | Select-Object Name, InterfaceDescription, LinkSpeed, Status, MacAddress | Format-List

Write-Host "`n=== USB DEVICES ===" -ForegroundColor Cyan
Get-PnpDevice -Class "USB" -EA SilentlyContinue | Where-Object { $_.Status -eq 'OK' } | Select-Object FriendlyName, DeviceID | Format-List
