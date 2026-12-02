[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Distribution,
    [Parameter(Mandatory)]
    [string]$ComputaRoot,
    [switch]$AllowWsl2ForDevelopment
)

$ErrorActionPreference = 'Stop'

function Invoke-WslChecked {
    param([string[]]$Arguments)
    & wsl.exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "WSL command failed with exit code $LASTEXITCODE."
    }
}

try {
    if (-not $ComputaRoot.StartsWith('/')) {
        throw '-ComputaRoot must be an absolute Linux path inside the selected WSL distribution.'
    }

    $distributionList = (& wsl.exe --list --verbose 2>&1 | Out-String) -replace "`0", ''
    if ($LASTEXITCODE -ne 0) {
        throw "Could not list WSL distributions.`n$distributionList"
    }
    $distributionPattern = '^\s*\*?\s*' + [regex]::Escape($Distribution) + '\s+\S+\s+(?<Version>[12])\s*$'
    $distributionLine = $distributionList -split '\r?\n' |
        Where-Object { $_ -match $distributionPattern } |
        Select-Object -First 1
    if (-not $distributionLine) {
        throw "Could not determine the WSL version for distribution '$Distribution'."
    }
    $wslVersion = [regex]::Match($distributionLine, $distributionPattern).Groups['Version'].Value
    if ($wslVersion -ne '1' -and -not $AllowWsl2ForDevelopment) {
        throw "Distribution '$Distribution' is WSL $wslVersion. Building inside WSL1 is required for the no-virtualization target; use -AllowWsl2ForDevelopment only for development testing."
    }
    if ($wslVersion -eq '2' -and $AllowWsl2ForDevelopment) {
        Write-Warning 'Building under WSL2 for development; this does not meet the no-virtualization target.'
    }

    $linuxProject = $ComputaRoot.TrimEnd('/') + '/project/linux'
    $runtime = $linuxProject + '/Build/Release/boxedwine'
    $preflight = @(
        '--distribution', $Distribution, '--exec', 'sh', '-lc',
        'command -v make >/dev/null && command -v g++ >/dev/null && pkg-config --exists sdl2 openssl libcurl minizip glu'
    )
    & wsl.exe @preflight
    if ($LASTEXITCODE -ne 0) {
        throw 'Build prerequisites are missing in the distribution. Install build-essential, libsdl2-dev, libssl-dev, libcurl4-openssl-dev, libminizip-dev, libgl-dev and libglu1-mesa-dev.'
    }

    $patchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-output-record-patch.py'
    $patchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $patchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $patchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa output-record patch into WSL.`n$patchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $patchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $rpcDumpPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-rpc-dump-patch.py'
    $rpcDumpPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $rpcDumpPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $rpcDumpPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa RPC dump patch into WSL.`n$rpcDumpPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $rpcDumpPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $resultTracePatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-syscall-result-trace-patch.py'
    $resultTracePatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $resultTracePatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $resultTracePatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa syscall result trace patch into WSL.`n$resultTracePatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $resultTracePatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $umountPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-umount2-patch.py'
    $umountPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $umountPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $umountPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa umount2 patch into WSL.`n$umountPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $umountPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $selectPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-select-syscall-patch.py'
    $selectPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $selectPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $selectPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa select syscall patch into WSL.`n$selectPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $selectPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $signalfdPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-signalfd-syscall-patch.py'
    $signalfdPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $signalfdPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $signalfdPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa signalfd syscall patch into WSL.`n$signalfdPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $signalfdPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $signalfdEagainPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-signalfd-eagain-patch.py'
    $signalfdEagainPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $signalfdEagainPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $signalfdEagainPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa signalfd EAGAIN patch into WSL.`n$signalfdEagainPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $signalfdEagainPatchPath,
        "$ComputaRoot/source/kernel/ksignal.cpp")
    $epollPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-epoll-readiness-patch.py'
    $epollPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $epollPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $epollPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa epoll readiness patch into WSL.`n$epollPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $epollPatchPath,
        "$ComputaRoot/include/kepoll.h", "$ComputaRoot/source/kernel/kepoll.cpp")
    $epollEdgePatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-epoll-edge-fix-patch.py'
    $epollEdgePatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $epollEdgePatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $epollEdgePatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa epoll edge fix into WSL.`n$epollEdgePatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $epollEdgePatchPath,
        "$ComputaRoot/source/kernel/kpoll.cpp")
    $dgramGenerationPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-dgram-epoll-generation-patch.py'
    $dgramGenerationPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $dgramGenerationPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $dgramGenerationPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa datagram epoll generation patch into WSL.`n$dgramGenerationPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $dgramGenerationPatchPath,
        $ComputaRoot)
    $forkPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-fork-syscall-patch.py'
    $forkPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $forkPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $forkPatchPath.StartsWith('/')) {
        throw "Could not translate fork syscall patch path to WSL: $forkPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $forkPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")
    $shebangPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-shebang-argv-patch.py'
    $shebangPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $shebangPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $shebangPatchPath.StartsWith('/')) {
        throw "Could not translate shebang argv patch path to WSL: $shebangPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $shebangPatchPath,
        "$ComputaRoot/source/kernel/kprocess.cpp")
    $argvPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-argv-startup-patch.py'
    $argvPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $argvPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $argvPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa argv startup patch into WSL.`n$argvPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $argvPatchPath,
        "$ComputaRoot/source/sdl/main.cpp")
    $extraZipPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-extra-zip-patch.py'
    $extraZipPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $extraZipPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $extraZipPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa extra-ZIP patch into WSL.`n$extraZipPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $extraZipPatchPath,
        "$ComputaRoot/source/sdl/main.cpp")

    $prefixOwnerPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-prefix-owner-bridge-patch.py'
    $prefixOwnerPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $prefixOwnerPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $prefixOwnerPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa prefix-owner patch into WSL.`n$prefixOwnerPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $prefixOwnerPatchPath,
        "$ComputaRoot/source/sdl/main.cpp")

    $inPlacePatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-inplace-mode-patch.py'
    $inPlacePatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $inPlacePatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $inPlacePatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa in-place patch into WSL.`n$inPlacePatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $inPlacePatchPath,
        "$ComputaRoot/source/sdl/main.cpp")
    $darlingRootfsScript = "$ComputaRoot/tools/rootfs-darling/build-darling-zip.sh"
    & wsl.exe --distribution $Distribution --exec test -f $darlingRootfsScript
    if ($LASTEXITCODE -eq 0) {
        $rootfsPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-rootfs-xdg-patch.py'
        $rootfsPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $rootfsPatchWindowsPath 2>&1 | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $rootfsPatchPath.StartsWith('/')) {
            throw "Could not map the Darwin_Computa rootfs dependency patch into WSL.`n$rootfsPatchPath"
        }
        Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $rootfsPatchPath,
            $darlingRootfsScript)
    }

    $pidfdPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-pidfd-dispatch-patch.py'
    $pidfdPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $pidfdPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $pidfdPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa pidfd dispatch patch into WSL.`n$pidfdPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $pidfdPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")

    $getgroupsPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-getgroups-syscall-patch.py'
    $getgroupsPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $getgroupsPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $getgroupsPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa getgroups syscall patch into WSL.`n$getgroupsPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $getgroupsPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")

    $credentialsPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-process-credentials-patch.py'
    $credentialsPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $credentialsPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $credentialsPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa process-credentials patch into WSL.`n$credentialsPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $credentialsPatchPath,
        $ComputaRoot)

    $openatPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-openat-dirfd-patch.py'
    $openatPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $openatPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $openatPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa openat patch into WSL.`n$openatPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $openatPatchPath,
        "$ComputaRoot/source/kernel/syscall64.cpp")

    $timerfdPatchWindowsPath = Join-Path $PSScriptRoot 'apply-darwin-timerfd-clock-patch.py'
    $timerfdPatchPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $timerfdPatchWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $timerfdPatchPath.StartsWith('/')) {
        throw "Could not map the Darwin_Computa timerfd clock patch into WSL.`n$timerfdPatchPath"
    }
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'python3', $timerfdPatchPath,
        $ComputaRoot)

    $flags = '-DASMJIT_NO_AARCH64 -DBOXEDWINE_64 -DBOXEDWINE_JIT -DBOXEDWINE_JIT_X64 -DBOXEDWINE_MULTI_THREADED -DBOXEDWINE_MEM_CACHE -DBOXEDWINE_HOST_EXCEPTIONS -DBOXEDWINE_GUEST_X64=1 -DBOXEDWINE_DARWIN=1'
    $makeFlags = 'EXTRA_CPP_FLAGS=' + $flags
    # Make does not track compiler flags in its dependencies. Always clean so
    # switching between the generic and Darwin builds cannot reuse empty/stale
    # x64 objects.
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'make', '-C', $linuxProject, 'clean')
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'make', '-C', $linuxProject, 'release', $makeFlags)

    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', $runtime, '--x64-selftest')
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', $runtime, '--darwin-selftest')

    $shimWindowsPath = Join-Path $PSScriptRoot 'build-darling-init-argv-shim.sh'
    $shimPath = (& wsl.exe --distribution $Distribution --exec wslpath -u $shimWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $shimPath.StartsWith('/')) {
        throw "Could not map the Darling argv shim builder into WSL.`n$shimPath"
    }
    $shimSourceWindowsPath = Join-Path $PSScriptRoot 'darling-init-argv-preload.cpp'
    $shimSourcePath = (& wsl.exe --distribution $Distribution --exec wslpath -u $shimSourceWindowsPath 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $shimSourcePath.StartsWith('/')) {
        throw "Could not map the Darling argv shim source into WSL.`n$shimSourcePath"
    }
    $distributionHome = (& wsl.exe --distribution $Distribution --exec sh -lc 'printf "%s" "$HOME"' 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $distributionHome.StartsWith('/')) {
        throw "Could not determine the distribution home for Darling's rootfs.`n$distributionHome"
    }
    $darlingOverlay = "$distributionHome/.local/share/Boxedwine/rootfs-darling/root"
    Invoke-WslChecked -Arguments @('--distribution', $Distribution, '--exec', 'bash', $shimPath,
        $shimSourcePath, $darlingOverlay)
    Write-Output "DARWIN_COMPUTA_BUILD=PASS"
    Write-Output "DARWIN_COMPUTA_RUNTIME=$runtime"
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 21
}
