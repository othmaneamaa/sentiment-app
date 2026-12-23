[CmdletBinding()]
param(
    [string]$Fichier,
    [string]$Retirer,
    [switch]$Remplacer,
    [string]$Question,
    [switch]$Versionner
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $root "outils_tp7.ps1")
$corpus = Join-Path $root "data\corpus"

if (($Fichier -and $Retirer) -or (-not $Fichier -and -not $Retirer)) {
    throw "Indiquez exactement un paramètre : -Fichier ou -Retirer."
}
if ($Remplacer -and -not $Fichier) {
    throw "-Remplacer s'utilise avec -Fichier."
}
if (-not $env:RAG_ADMIN_API_KEY) {
    throw "Définissez RAG_ADMIN_API_KEY avec une clé admin déclarée dans API_KEYS."
}

New-Item -ItemType Directory -Force -Path $corpus | Out-Null
if ($Fichier) {
    $source = (Resolve-Path -LiteralPath $Fichier).Path
    if ([IO.Path]::GetExtension($source) -ne ".md") {
        throw "Le document doit être un fichier .md."
    }
    $destination = Join-Path $corpus ([IO.Path]::GetFileName($source))
    if ((Test-Path -LiteralPath $destination) -and -not $Remplacer) {
        throw "Le document existe déjà : utilisez -Remplacer pour le mettre à jour."
    }
    Copy-Item -LiteralPath $source -Destination $destination -Force:$Remplacer
} else {
    if ([IO.Path]::GetFileName($Retirer) -ne $Retirer -or
        [IO.Path]::GetExtension($Retirer) -ne ".md") {
        throw "-Retirer doit être le nom d'un fichier .md situé dans data\corpus."
    }
    $destination = Join-Path $corpus $Retirer
    if (-not (Test-Path -LiteralPath $destination -PathType Leaf)) {
        throw "Document introuvable : $Retirer"
    }
    Remove-Item -LiteralPath $destination
}

$apiUrl = if ($env:API_URL) { $env:API_URL.TrimEnd("/") } else { "http://127.0.0.1:8000" }
$adminHeaders = @{ "X-API-Key" = $env:RAG_ADMIN_API_KEY }
$indexed = Invoke-RestMethod -Method Post -Uri "$apiUrl/v1/rag/ingest" `
    -Headers $adminHeaders -ContentType "application/json" -Body "{}"
Write-Host "Indexation terminée : $($indexed.chunks) passages dans $($indexed.documents.Count) document(s)."

if ($Question) {
    if (-not $env:API_KEY) {
        throw "Définissez API_KEY avec une clé client ou admin pour tester une question."
    }
    $body = @{ question = $Question } | ConvertTo-Json
    $answer = Invoke-RestMethod -Method Post -Uri "$apiUrl/v1/rag/ask" `
        -Headers @{ "X-API-Key" = $env:API_KEY } -ContentType "application/json" -Body $body
    $answer | ConvertTo-Json -Depth 8
}

if ($Versionner) {
    git -C $root add -- "data/corpus"
    if ($LASTEXITCODE -ne 0) {
        throw "Échec de git add."
    }
    Write-Host "Corpus ajouté à l'index Git. Vérifiez le diff avant de créer un commit."
}
