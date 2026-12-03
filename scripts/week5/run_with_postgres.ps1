param(
    [Parameter(Mandatory)][ValidateSet('matched','ui')][string]$Stage,
    [Parameter(Mandatory)][string]$RunId,
    [Parameter(Mandatory)][string]$PgBin
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$scratch = Join-Path $repo '.build/experiment-completion'
$cluster = Join-Path $scratch 'postgres'
$control = Join-Path $PgBin 'pg_ctl.exe'
$log = Join-Path $scratch 'postgres-server.log'

New-Item -ItemType Directory -Force $scratch | Out-Null
if (-not (Test-Path (Join-Path $cluster 'PG_VERSION'))) {
    & (Join-Path $PgBin 'initdb.exe') --pgdata $cluster --username carbontrace_local --auth-local trust --auth-host trust --encoding UTF8 --locale C --no-sync
    if ($LASTEXITCODE -ne 0) { throw "Could not initialise the dedicated PostgreSQL cluster." }
}
& $control -D $cluster -l $log -o '-h 127.0.0.1 -p 55433' -w -t 25 start
if ($LASTEXITCODE -ne 0) { throw "Could not start the dedicated PostgreSQL cluster." }
try {
    $env:CARBONTRACE_COMPLETION_DATABASE = 'host=127.0.0.1 port=55433 dbname=postgres user=carbontrace_local'
    & python -B (Join-Path $PSScriptRoot 'run.py') $Stage $RunId
    $status = $LASTEXITCODE
}
finally {
    & $control -D $cluster -m fast -w stop
}
exit $status
