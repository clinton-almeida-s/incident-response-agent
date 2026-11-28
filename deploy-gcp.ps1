# Incident Response Agent — GCP Deployment Script (PowerShell)
# Usage: $env:PROJECT_ID="my-project"; .\deploy-gcp.ps1

[CmdletBinding()]
param(
    [string]$ProjectId = $env:PROJECT_ID ?? "your-gcp-project-id",
    [string]$Region   = $env:REGION   ?? "us-central1",
    [string]$SlackWebhook = $env:SLACK_WEBHOOK_URL ?? ""
)

$ServiceName = "incident-response-agent"
$Image       = "gcr.io/$ProjectId/$ServiceName"

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "Incident Response Agent — GCP Deployment" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Project: $ProjectId"  -ForegroundColor Yellow
Write-Host "Region:  $Region"     -ForegroundColor Yellow
Write-Host "Service: $ServiceName"-ForegroundColor Yellow
Write-Host ""

# Locate gcloud
$GcloudPaths = @(
    "${env:ProgramFiles}\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
    "${env:ProgramFiles(x86)}\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
    "${env:LOCALAPPDATA}\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
)
$Gcloud = ($GcloudPaths | Where-Object { Test-Path $_ }) | Select-Object -First 1
if (-not $Gcloud) {
    Write-Host "[ERROR] gcloud not found. Install from: https://dl.google.com/dl/cloudsdk/channels/rapid/GoogleCloudSDKInstaller.exe" -ForegroundColor Red
    exit 1
}

& $Gcloud auth list --filter=status:ACTIVE > $null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[!] No active authentication. Run: gcloud auth login" -ForegroundColor Yellow
    exit 1
}

Write-Host "[*] Setting project to $ProjectId..." -ForegroundColor Green
& $Gcloud config set project $ProjectId 2>$null

$Apis = @("run.googleapis.com","cloudbuild.googleapis.com","artifactregistry.googleapis.com","pubsub.googleapis.com")
foreach ($Api in $Apis) {
    Write-Host "[*] Enabling $Api..." -ForegroundColor Gray
    & $Gcloud services enable $Api --project=$ProjectId 2>$null
}

Write-Host "[*] Building Docker image..." -ForegroundColor Green
& $Gcloud builds submit --tag $Image .

Write-Host "[*] Deploying to Cloud Run..." -ForegroundColor Green
$EnvVars = @{}
if ($env:ANTHROPIC_API_KEY) { $EnvVars["ANTHROPIC_API_KEY"] = $env:ANTHROPIC_API_KEY }
if ($SlackWebhook)           { $EnvVars["SLACK_WEBHOOK_URL"] = $SlackWebhook }

$DeployArgs = @(
    "run", "deploy", $ServiceName,
    "--image", $Image,
    "--platform", "managed",
    "--region", $Region,
    "--allow-unauthenticated",
    "--memory", "512Mi",
    "--cpu", "1",
    "--min-instances", "0",
    "--max-instances", "5"
)
if ($EnvVars.Count -gt 0) {
    $Pairs = @()
    foreach ($k in $EnvVars.Keys) { $Pairs += "$k=$($EnvVars[$k])" }
    $DeployArgs += "--set-env-vars" + ($Pairs -join ",")
}
& $Gcloud $DeployArgs

Write-Host ""
Write-Host "[+] Deployment complete!" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Create Pub/Sub topic: gcloud pubsub topics create incident-alerts"
Write-Host "  2. Publish a test message:"
Write-Host "     gcloud pubsub topics publish incident-alerts --message='{`"message`":`"test`",`"severity`":`"high`"}'"
Write-Host "  3. Test locally:"
Write-Host "     python -m incident_response.gcp_handler '{""message"":""test"",""severity"":""high""}'"
