<#
.SYNOPSIS
  PanelGo agentini Windows'ga kirganda fonda (oynasiz) ishga tushiradi.
.EXAMPLE
  .\scripts\autostart.ps1 on
  .\scripts\autostart.ps1 off
#>
param([ValidateSet('on', 'off')][string]$Action = 'on')

$name = 'PanelGo'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$pyw = Join-Path $root '.venv\Scripts\pythonw.exe'

if ($Action -eq 'off') {
  Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
  'Avtomatik ishga tushish o''chirildi.'
  return
}

$act = New-ScheduledTaskAction -Execute $pyw -Argument '-m panelgo.agent' -WorkingDirectory $root
$trg = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $name -Action $act -Trigger $trg -Settings $set -Force | Out-Null
'Tayyor: PanelGo har safar Windows''ga kirganda fonda ishga tushadi.'
'Telefon manzili: ' + (Join-Path $root 'link.txt')
