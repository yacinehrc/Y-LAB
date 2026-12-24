param([string]$Exe, [string]$Modeles)
$env:OLLAMA_HOST = '0.0.0.0:11434'
$env:OLLAMA_MODELS = $Modeles
& $Exe serve
