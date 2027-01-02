# Start the Chroma vector DB server (data persisted on D:).
# Consumer and query processes both connect to it at 127.0.0.1:8000.
param([string]$DataDir = "D:\Tools\chroma-data")
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
& "$root\.venv\Scripts\chroma.exe" run --path $DataDir --host 127.0.0.1 --port 8000
