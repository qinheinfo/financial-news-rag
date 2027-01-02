# Start a native single-node Kafka on Windows (for machines where Docker is unavailable).
# First run formats storage and creates the financial-news topic (3 partitions).
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\windows\start-kafka.ps1
param(
    [string]$KafkaHome = "D:\Tools\kafka_2.13-4.1.2",
    [string]$JavaHome = "D:\Tools\jre21",
    [string]$DataDir = "D:\Tools\kafka-data"
)

$ErrorActionPreference = "Stop"
$env:JAVA_HOME = $JavaHome
$env:PATH = "$JavaHome\bin;$env:PATH"
# Setting the heap explicitly skips kafka-server-start.bat's `wmic` call (wmic is gone on Windows 11).
# 512 MB is plenty for a single dev broker and leaves RAM for Ollama.
if (-not $env:KAFKA_HEAP_OPTS) { $env:KAFKA_HEAP_OPTS = "-Xmx512M -Xms512M" }
$config = Join-Path $PSScriptRoot "kafka-server.properties"
$bin = Join-Path $KafkaHome "bin\windows"

if (-not (Test-Path (Join-Path $DataDir "meta.properties"))) {
    Write-Host "Formatting Kafka storage in $DataDir ..."
    & "$bin\kafka-storage.bat" format --standalone -t "4L6g3nShT-eMCtK--X86sw" -c $config
}

Write-Host "Starting Kafka on localhost:39092 (Ctrl+C to stop) ..."
& "$bin\kafka-server-start.bat" $config
