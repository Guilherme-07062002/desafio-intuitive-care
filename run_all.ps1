$ErrorActionPreference = "Stop"

function Ensure-Venv {
    param([string]$Root)
    $venvPath = Join-Path $Root ".venv"
    if (-not (Test-Path $venvPath)) {
        Write-Host "Criando venv..."
        python -m venv $venvPath
    }
    return (Join-Path $venvPath "Scripts\python.exe")
}

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Ensure-Venv -Root $root

Write-Host "Instalando dependências (etapa 1/2)..."
& $python -m pip install -r (Join-Path $root "1-integracao-api\requirements.txt")

Write-Host "Instalando dependências (backend)..."
& $python -m pip install -r (Join-Path $root "4-interface-e-api\backend\requirements.txt")

Write-Host "Rodando etapa 1 (integração)..."
& $python (Join-Path $root "1-integracao-api\main.py")

Write-Host "Rodando etapa 2 (transformação)..."
& $python (Join-Path $root "2-transformacao-validacao\main.py")

Write-Host "Subindo backend..."
Start-Process -WorkingDirectory (Join-Path $root "4-interface-e-api\backend") `
    -FilePath $python `
    -ArgumentList "-m uvicorn main:app --reload --port 8000"

Write-Host "Instalando dependências do frontend..."
Push-Location (Join-Path $root "4-interface-e-api\frontend")
if (-not (Test-Path "node_modules")) {
    npm install
}

Write-Host "Subindo frontend..."
Start-Process -WorkingDirectory (Join-Path $root "4-interface-e-api\frontend") `
    -FilePath "npm" `
    -ArgumentList "run dev"
Pop-Location

Write-Host "Tudo pronto. Acesse http://localhost:5173"
