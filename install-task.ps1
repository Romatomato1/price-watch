# Registers a Windows scheduled task that checks prices at 9:00 and 19:00 daily, then pushes the
# dashboard to GitHub Pages. Catches up after the PC was asleep/off. Re-run to update; -Remove to delete.
param([switch]$Remove, [string[]]$Times = @("09:00", "19:00"))

$name = "PriceWatch"
if ($Remove) { Unregister-ScheduledTask -TaskName $name -Confirm:$false; "Removed $name"; return }

$python = (Get-Command python).Source
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $python }

$action   = New-ScheduledTaskAction -Execute $pythonw -Argument "-m pricewatch check --quiet --push" -WorkingDirectory $PSScriptRoot
$triggers = $Times | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings `
    -Description "Product price tracker (repos/price-watch)" -Force | Out-Null
"Registered $name at $($Times -join ', ') using $pythonw"
