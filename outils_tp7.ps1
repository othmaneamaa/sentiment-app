$envFile = Join-Path $PSScriptRoot ".env"
if (Test-Path -LiteralPath $envFile -PathType Leaf) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#") -or $trimmed -notmatch "^([^=]+)=(.*)$") {
            continue
        }
        $name = $Matches[1].Trim()
        $value = $Matches[2].Trim().Trim('"').Trim("'")
        if (-not [Environment]::GetEnvironmentVariable($name, "Process")) {
            Set-Item -Path "Env:$name" -Value $value
        }
    }
}
if (-not $env:API_URL) { $env:API_URL = "http://127.0.0.1:8000" }

function Send-Json {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][object]$Body
    )
    $headers = @{ "X-API-Key" = $env:API_KEY }
    Invoke-RestMethod -Method Post -Uri "$($env:API_URL)$Path" -Headers $headers `
        -ContentType "application/json" -Body ($Body | ConvertTo-Json -Depth 8)
}

function Ask-Rag {
    param(
        [Parameter(Mandatory = $true)][string]$Question,
        [string]$Tp
    )
    $body = @{ question = $Question }
    if ($Tp) { $body.tp = $Tp }
    Send-Json -Path "/v1/rag/ask" -Body $body
}

function Get-RagStats {
    Invoke-RestMethod -Method Get -Uri "$($env:API_URL)/v1/rag/stats" `
        -Headers @{ "X-API-Key" = $env:API_KEY }
}

function Ask-Llm {
    param([Parameter(Mandatory = $true)][string]$Prompt)
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Prompt))
    python -c "import base64; from llm.client import complete; print(complete(base64.b64decode('$encoded').decode('utf-8'))[0])"
}

function Test-Ollama {
    if (-not $env:LLM_BASE_URL) { throw "LLM_BASE_URL absent du fichier .env." }
    Invoke-RestMethod -Method Get -Uri "$($env:LLM_BASE_URL.TrimEnd('/'))/models"
}
