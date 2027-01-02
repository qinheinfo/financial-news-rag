# Create the financial-news topic on the native Kafka (same as README's docker command).
param(
    [string]$KafkaHome = "D:\Tools\kafka_2.13-4.1.2",
    [string]$JavaHome = "D:\Tools\jre21"
)
$env:JAVA_HOME = $JavaHome
$env:PATH = "$JavaHome\bin;$env:PATH"
& "$KafkaHome\bin\windows\kafka-topics.bat" --bootstrap-server localhost:39092 `
    --create --if-not-exists --topic financial-news --partitions 3 --replication-factor 1
& "$KafkaHome\bin\windows\kafka-topics.bat" --bootstrap-server localhost:39092 --describe --topic financial-news
