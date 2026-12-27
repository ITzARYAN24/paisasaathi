# Adds IBM Granite 4 to your watsonx Orchestrate trial.
# Your API key is typed hidden and is not written into this file.
$ErrorActionPreference = "Stop"
$orchestrateUrl = Read-Host "Orchestrate service URL (Settings > API details)"
$projectId = Read-Host "watsonx.ai project ID"
$here = Join-Path $env:USERPROFILE "paisasaathi-granite"
New-Item -ItemType Directory -Force $here | Out-Null
@"
spec_version: v1
kind: model
name: watsonx/ibm/granite-4-h-small
display_name: Granite 4 H Small (watsonx.ai)
description: IBM Granite 4 H Small from the free watsonx.ai Lite plan in Dallas
model_type: chat
provider_config:
  custom_host: https://us-south.ml.cloud.ibm.com
  watsonx_project_id: $projectId
"@ | Set-Content -Encoding ASCII "$here\granite-model.yaml"
$env:PYTHONUTF8 = "1"

function Check($step) {
    if ($LASTEXITCODE -ne 0) { throw "Stopped at: $step. Copy the message above (it should not show your key)." }
}

Write-Host "1/5 Installing IBM's Orchestrate tool in its own folder..."
$venv = Join-Path $here "venv"
if (-not (Test-Path $venv)) { python -m venv $venv; Check "creating the folder (needs Python 3.11 to 3.14)" }
& "$venv\Scripts\python.exe" -m pip install --quiet "ibm-watsonx-orchestrate==3.0.0"; Check "install"
$wxo = "$venv\Scripts\orchestrate.exe"

$secure = Read-Host "Paste your IBM Cloud API key (it stays hidden), then press Enter" -AsSecureString
$key = [System.Net.NetworkCredential]::new("", $secure).Password

try {
    Write-Host "2/5 Connecting to your Orchestrate..."
    & $wxo env add -n paisasaathi -u $orchestrateUrl --type ibm_iam; Check "env add"
    & $wxo env activate paisasaathi --api-key $key; Check "sign in"

    Write-Host "3/5 Creating the connection..."
    & $wxo connections add -a watsonx_credentials   # an "already exists" message is fine on a second run
    foreach ($e in "draft", "live") {
        & $wxo connections configure -a watsonx_credentials --env $e -k key_value -t team; Check "connection settings ($e)"
        & $wxo connections set-credentials -a watsonx_credentials --env $e -e "api_key=$key"; Check "connection key ($e)"
    }

    Write-Host "4/5 Adding Granite..."
    & $wxo models import --file "$here\granite-model.yaml" --app-id watsonx_credentials; Check "adding the model"

    Write-Host "5/5 Testing Granite..."
    & $wxo models validate --name "virtual-model/watsonx/ibm/granite-4-h-small"
    Write-Host "Finished. Read the test result above."
}
finally { $key = $null }
