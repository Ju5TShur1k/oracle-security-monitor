$ErrorActionPreference = 'Stop'
$running = docker inspect --format '{{.State.Running}}' kp-ib-oracle
if ($LASTEXITCODE -ne 0) { throw 'Existing Oracle container kp-ib-oracle was not found.' }
if ($running -ne 'true') {
    docker start kp-ib-oracle
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
$networks = docker network ls --filter name=kp-ib-net --format '{{.Name}}'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($networks -notcontains 'kp-ib-net') {
    docker network create kp-ib-net | Out-Null
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
$members = docker network inspect kp-ib-net --format '{{range .Containers}}{{println .Name}}{{end}}'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($members -notcontains 'kp-ib-oracle') {
    docker network connect kp-ib-net kp-ib-oracle
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
for ($attempt = 0; $attempt -lt 36; $attempt++) {
    $state = docker inspect --format '{{.State.Status}}/{{.State.Health.Status}}' kp-ib-oracle
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if ($state -eq 'running/healthy') { break }
    if ($state -notlike 'running/*') { throw "Oracle stopped: $state" }
    Start-Sleep -Seconds 5
}
if ($state -ne 'running/healthy') { throw "Oracle did not become ready: $state" }

$savedPassword = $env:KP_IB_DB_PASSWORD
try {
    if (-not $savedPassword) {
        $password = Read-Host 'Oracle password for KP_IB' -AsSecureString
        $env:KP_IB_DB_PASSWORD = [System.Net.NetworkCredential]::new('', $password).Password
    }
    docker compose --file (Join-Path $PSScriptRoot 'compose.yaml') up --detach --build --wait @args
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    $env:KP_IB_DB_PASSWORD = $savedPassword
}
