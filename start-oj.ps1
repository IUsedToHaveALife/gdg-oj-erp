param([string]$Runtime = 'D:\gdg-oj-runtime')
$ErrorActionPreference = 'Stop'
$runtimePath = (Resolve-Path -LiteralPath $Runtime).Path.Replace('\','/')
$qemu = "$runtimePath/q64/qemu-system-x86_64.exe"
if (Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" |
        Where-Object { $_.CommandLine -like "*$runtimePath/debian.qcow2*" }) {
    Write-Output 'GDG OJ VM is already running.'
    return
}
$argsForVm = @(
    '-L', ('"{0}/q64/share"' -f $runtimePath), '-machine', 'q35',
    '-accel', 'whpx', '-accel', 'tcg,thread=multi', '-cpu', 'max', '-m', '4096', '-smp', '4',
    '-drive', ('"file={0}/debian.qcow2,if=virtio,format=qcow2"' -f $runtimePath),
    '-drive', ('"file={0}/seed.iso,if=virtio,format=raw,readonly=on"' -f $runtimePath),
    '-nic', 'user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:18765-:8000,hostfwd=tcp:127.0.0.1:18222-:22',
    '-display', 'none', '-serial', ('"file:{0}/boot.log"' -f $runtimePath), '-monitor', 'none'
)
$vm = Start-Process -FilePath $qemu -ArgumentList $argsForVm -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 2
if ($vm.HasExited) { throw "QEMU stopped with exit code $($vm.ExitCode)" }
Write-Output "VM PID $($vm.Id). Contest: http://127.0.0.1:18765/contest/gdgkhoidong"
