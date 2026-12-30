param(
    [string]$Python = "python",
    [string]$InnoSetupCompiler = ""
)

$ErrorActionPreference = "Stop"
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Invoke-CheckedCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Executable,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    Write-Host "> $Executable $($Arguments -join ' ')"
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE`: $Executable"
    }
}

Push-Location $repositoryRoot
try {
    Invoke-CheckedCommand -Executable $Python -Arguments @("-m", "pytest", "-q")
    Invoke-CheckedCommand -Executable $Python -Arguments @("build/make_icon.py", "--output", "build/ContextVault.ico")
    Invoke-CheckedCommand -Executable $Python -Arguments @("-m", "PyInstaller", "--noconfirm", "--clean", "build/ContextVault.spec")

    if (-not $InnoSetupCompiler) {
        $compiler = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
        if ($compiler) {
            $InnoSetupCompiler = $compiler.Source
        }
        else {
            $candidatePaths = @(
                (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
                (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
            ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
            if ($candidatePaths.Count -gt 0) {
                $InnoSetupCompiler = $candidatePaths[0]
            }
        }
    }

    if (-not $InnoSetupCompiler -or -not (Test-Path -LiteralPath $InnoSetupCompiler)) {
        throw "Inno Setup compiler not found. Install Inno Setup 6 or pass -InnoSetupCompiler <path-to-ISCC.exe>."
    }
    Invoke-CheckedCommand -Executable $InnoSetupCompiler -Arguments @("build/installer.iss")
}
finally {
    Pop-Location
}