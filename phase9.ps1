[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Setup', 'Admin', 'Api', 'Web', 'Test')]
    [string] $Action
)

$ErrorActionPreference = 'Stop'
$phase9Backend = Join-Path $PSScriptRoot 'backend'
$phase9Frontend = Join-Path $PSScriptRoot 'frontend'
$phase9Python = Join-Path $phase9Backend '.venv/Scripts/python.exe'

function Invoke-Phase9 {
    param([string] $Program, [string[]] $Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}

$phase9Location = if ($Action -eq 'Web') { $phase9Frontend } else { $phase9Backend }
Push-Location -LiteralPath $phase9Location
try {
    if ($Action -eq 'Setup') {
        if (!(Test-Path -LiteralPath $phase9Python)) {
            Invoke-Phase9 python @('-m', 'venv', '.venv')
        }
        Invoke-Phase9 $phase9Python @('-m', 'pip', 'install', '-r', 'requirements.txt')
        $phase9EnvFile = Join-Path $phase9Backend '.env'
        $phase9HasKey = (Test-Path -LiteralPath $phase9EnvFile) -and
            (Select-String -LiteralPath $phase9EnvFile -Pattern '^\s*(?:export\s+)?OPSGRAPH_JWT_KEY\s*=' -Quiet)
        if (!$env:OPSGRAPH_JWT_KEY -and !$phase9HasKey) {
            $phase9Bytes = New-Object byte[] 32
            $phase9Random = [Security.Cryptography.RandomNumberGenerator]::Create()
            try { $phase9Random.GetBytes($phase9Bytes) } finally { $phase9Random.Dispose() }
            $phase9Hex = [BitConverter]::ToString($phase9Bytes).Replace('-', '').ToLowerInvariant()
            [IO.File]::AppendAllText($phase9EnvFile, "`r`nOPSGRAPH_JWT_KEY=$phase9Hex`r`n")
        }
        Push-Location -LiteralPath $phase9Frontend
        try { Invoke-Phase9 npm.cmd @('ci') } finally { Pop-Location }
        Write-Output 'Dependencies and local signing configuration are ready.'
    } elseif ($Action -eq 'Web') {
        Invoke-Phase9 npm.cmd @('run', 'dev', '--', '--strictPort')
    } else {
        if (!(Test-Path -LiteralPath $phase9Python)) { throw 'Run the Setup action first.' }
        switch ($Action) {
            'Admin' { Invoke-Phase9 $phase9Python @('-m', 'auth.bootstrap') }
            'Api' {
                $phase9Listeners = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue |
                    Where-Object { $_.LocalAddress -in @('127.0.0.1', '0.0.0.0', '::', '::ffff:127.0.0.1') }
                if ($phase9Listeners) {
                    try {
                        $phase9Api = Invoke-RestMethod 'http://127.0.0.1:8000/' -TimeoutSec 2
                        $phase9Health = Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2
                    } catch {
                        $phase9Health = $null
                    }
                    if ($phase9Api.application -eq 'OpsGraph AI' -and $phase9Api.version -like '9.*' -and
                        $phase9Health.status -eq 'healthy') {
                        Write-Output 'OpsGraph AI Phase 9 is already running at http://127.0.0.1:8000.'
                        return
                    }
                    $phase9Owners = ($phase9Listeners.OwningProcess | Sort-Object -Unique) -join ', '
                    throw "Port 8000 is in use by process $phase9Owners. Close that service before starting the OpsGraph AI API."
                }
                Invoke-Phase9 $phase9Python @(
                    '-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000',
                    '--workers', '1', '--no-proxy-headers', '--no-access-log'
                )
            }
            'Test' { Invoke-Phase9 $phase9Python @('-m', 'pytest', '-q', 'tests') }
        }
    }
} finally {
    Pop-Location
}
