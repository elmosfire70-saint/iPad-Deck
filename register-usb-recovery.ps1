# 현재 연결된 iPad 한 대만 다시 시작할 수 있는 수동 실행 작업을 등록한다.
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$devices = @(Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -match '^USB\\VID_05AC&PID_12AB\\[a-zA-Z0-9-]+$'
})
if ($devices.Count -ne 1) { throw 'Connect exactly one supported iPad.' }

# 일반 사용자가 수정할 수 있는 프로젝트 파일은 예약 작업에서 실행하지 않는다.
$exe = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'iPadDeckUsbRecovery.exe'
if (Test-Path -LiteralPath $exe) {
    $existing = Get-ScheduledTask -TaskName 'iPad Deck USB Recovery'
    if ($existing.Actions.Count -ne 1 -or $existing.Actions[0].Execute -ne $exe) {
        throw 'Unexpected recovery tool path.'
    }
}
& "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe "/out:$exe" "$PSScriptRoot\UsbRecovery.cs"
if ($LASTEXITCODE -ne 0) { throw 'Could not build the recovery tool.' }

$service = New-Object -ComObject Schedule.Service
$service.Connect()
$task = $service.NewTask(0)
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$task.Principal.UserId = $sid
$task.Principal.LogonType = 3
$task.Principal.RunLevel = 1
$task.Settings.DisallowStartIfOnBatteries = $false
$task.Settings.StopIfGoingOnBatteries = $false
$task.Settings.ExecutionTimeLimit = 'PT1M'
$action = $task.Actions.Create(0)
$action.Path = $exe
$action.Arguments = '"' + $devices[0].InstanceId + '"'
# 표준 권한의 컨트롤러에는 읽기와 실행만 허용한다.
$acl = "D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGX;;;$sid)"
$null = $service.GetFolder('\').RegisterTaskDefinition(
    'iPad Deck USB Recovery', $task, 6, $sid, $null, 3, $acl)
