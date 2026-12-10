<#
.SYNOPSIS
  PanelGo uchun virtual monitor (Virtual Display Driver, MIT, SignPath imzosi) ni o'rnatadi yoki olib tashlaydi.

.EXAMPLE
  .\scripts\virtual-display.ps1 install     # o'rnatish (telefon uchun 1280x720)
  .\scripts\virtual-display.ps1 remove      # olib tashlash
  .\scripts\virtual-display.ps1 status

  Administrator huquqi kerak.
#>
param([ValidateSet('install', 'remove', 'status')][string]$Action = 'status')

$ErrorActionPreference = 'Stop'
$driverDir = Join-Path $PSScriptRoot '..\drivers\vdd' | Resolve-Path
$inf = Join-Path $driverDir 'MttVDD.inf'
$hwid = 'Root\MttVDD'
# Drayver sozlamalarni shu yerdan o'qiydi
$settingsDir = 'C:\VirtualDisplayDriver'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RootDevice {
  [StructLayout(LayoutKind.Sequential)] public struct SP_DEVINFO_DATA { public int cbSize; public Guid ClassGuid; public int DevInst; public IntPtr Reserved; }
  [DllImport("setupapi.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern IntPtr SetupDiCreateDeviceInfoList(ref Guid g, IntPtr hwnd);
  [DllImport("setupapi.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool SetupDiCreateDeviceInfoW(IntPtr set, string name, ref Guid g, string desc, IntPtr hwnd, int flags, ref SP_DEVINFO_DATA d);
  [DllImport("setupapi.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool SetupDiSetDeviceRegistryPropertyW(IntPtr set, ref SP_DEVINFO_DATA d, int prop, byte[] buf, int size);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiCallClassInstaller(int fn, IntPtr set, ref SP_DEVINFO_DATA d);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
  [DllImport("newdev.dll", SetLastError=true, CharSet=CharSet.Unicode)] static extern bool UpdateDriverForPlugAndPlayDevicesW(IntPtr hwnd, string hwid, string inf, int flags, out bool reboot);
  public static bool Create(string hwid, string inf) {
    Guid display = new Guid("4d36e968-e325-11ce-bfc1-08002be10318");
    IntPtr set = SetupDiCreateDeviceInfoList(ref display, IntPtr.Zero);
    var d = new SP_DEVINFO_DATA(); d.cbSize = Marshal.SizeOf(d);
    if (!SetupDiCreateDeviceInfoW(set, "Display", ref display, null, IntPtr.Zero, 1 /*DICD_GENERATE_ID*/, ref d)) throw new System.ComponentModel.Win32Exception();
    byte[] ids = System.Text.Encoding.Unicode.GetBytes(hwid + "\0\0");
    if (!SetupDiSetDeviceRegistryPropertyW(set, ref d, 1 /*SPDRP_HARDWAREID*/, ids, ids.Length)) throw new System.ComponentModel.Win32Exception();
    if (!SetupDiCallClassInstaller(0x19 /*DIF_REGISTERDEVICE*/, set, ref d)) throw new System.ComponentModel.Win32Exception();
    SetupDiDestroyDeviceInfoList(set);
    bool reboot;
    if (!UpdateDriverForPlugAndPlayDevicesW(IntPtr.Zero, hwid, inf, 1 /*INSTALLFLAG_FORCE*/, out reboot)) throw new System.ComponentModel.Win32Exception();
    return reboot;
  }
}
'@

function Get-Vdd { Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.HardwareID -contains $hwid } }

switch ($Action) {
  'status' {
    $dev = Get-Vdd
    if ($dev) { $dev | Select-Object FriendlyName, Status, InstanceId | Format-Table -AutoSize } else { 'Virtual monitor o''rnatilmagan.' }
  }
  'install' {
    if (Get-Vdd) { 'Virtual monitor allaqachon o''rnatilgan.'; return }
    New-Item -ItemType Directory -Force $settingsDir | Out-Null
    # Telefon ekraniga mos o'lchamni birinchi qo'yamiz (Redmi Go: 1280x720)
    $xml = Get-Content (Join-Path $driverDir 'vdd_settings.xml') -Raw
    $phone = "<resolution>`n            <width>1280</width>`n            <height>720</height>`n            <refresh_rate>60</refresh_rate>`n        </resolution>`n        "
    $xml = $xml -replace '(<resolutions>\s*)', "`$1$phone"
    Set-Content (Join-Path $settingsDir 'vdd_settings.xml') $xml -Encoding UTF8
    $reboot = [RootDevice]::Create($hwid, "$inf")
    Start-Sleep -Seconds 3
    Get-Vdd | Select-Object FriendlyName, Status | Format-Table -AutoSize
    if ($reboot) { 'Windows qayta yuklashni so''rayapti.' }
  }
  'remove' {
    $devs = Get-Vdd
    foreach ($d in $devs) { pnputil /remove-device $d.InstanceId | Out-Null }
    $pkg = pnputil /enum-drivers | Select-String -Context 1, 0 'mttvdd.inf' | ForEach-Object { ($_.Context.PreContext[0] -split ':\s*')[1] }
    foreach ($p in $pkg) { if ($p) { pnputil /delete-driver $p /uninstall /force | Out-Null } }
    'Virtual monitor olib tashlandi.'
  }
}
