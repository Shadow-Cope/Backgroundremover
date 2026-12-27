$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
uv python install 3.12
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
New-Item -ItemType Directory -Force models | Out-Null
if (!(Test-Path models\birefnet-general-lite.onnx)) {
  curl.exe -L --fail --retry 2 -o models\birefnet-general-lite.onnx https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx
  if ($LASTEXITCODE -ne 0) { throw 'Model download failed.' }
}
