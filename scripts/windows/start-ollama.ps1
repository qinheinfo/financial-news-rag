# Start the Ollama server with models stored on D: and memory settings that let
# qwen3:4b-instruct fit a 4 GB GPU (flash attention + 8-bit KV cache).
$env:OLLAMA_MODELS = "D:\Tools\ollama-models"
$env:OLLAMA_FLASH_ATTENTION = "1"
$env:OLLAMA_KV_CACHE_TYPE = "q8_0"
& "D:\Tools\Ollama\ollama.exe" serve
