# Windows x64, PowerShell 5.1+, git and curl.exe. Run from a trusted checkout.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
New-Item -ItemType Directory -Force .runtime | Out-Null
$env:UV_PYTHON_INSTALL_DIR = "$PSScriptRoot\.runtime\python"
$env:UV_CACHE_DIR = "$PSScriptRoot\.runtime\cache"
$uv = '.runtime\tools\uv.exe'
$python = '.runtime\venv\Scripts\python.exe'
$comfy = '.runtime\ComfyUI'
$checkpoint = "$comfy\models\checkpoints\sd_xl_base_1.0.safetensors"
function Get-VerifiedAsset([string]$url, [string]$target, [string]$checksum) {
    if (!(Test-Path -LiteralPath $target)) {
        curl.exe -fSL --retry 3 -C - -o "$target.part" $url
        if ($LASTEXITCODE -ne 0) { throw "Download failed for $target" }
        if ((Get-FileHash -LiteralPath "$target.part").Hash -ne $checksum) { throw "Checksum mismatch for $target.part" }
        Move-Item -LiteralPath "$target.part" -Destination $target
    } elseif ((Get-FileHash -LiteralPath $target).Hash -ne $checksum) {
        throw "Existing $target differs. Review and back it up before retrying."
    }
}
Get-VerifiedAsset 'https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip' '.runtime\uv.zip' '4599E5FCAB7F4EB1C1524C2EAD0A95F825971B5D32015CDC22477193B4B7E27F'
if (!(Test-Path -LiteralPath $uv)) {
    Expand-Archive .runtime\uv.zip -DestinationPath .runtime\tools
}
if (!(Test-Path -LiteralPath $comfy)) {
    git clone --depth 1 --branch v0.49.0 https://github.com/Comfy-Org/ComfyUI.git $comfy
    if ($LASTEXITCODE) {throw 'ComfyUI clone failed'}
}
if ((git -C $comfy rev-parse HEAD) -ne '81ede5430d11d1b4020e8bf0d84fbf990896696e') {
    throw 'Existing ComfyUI revision differs from the tested version.'
}
if (!(Test-Path -LiteralPath $python)) {
    & $uv venv --python 3.12.16 .runtime\venv
    if ($LASTEXITCODE) {throw 'Python setup failed'}
}
& $uv pip install --python $python --index-url https://download.pytorch.org/whl/cu130 'torch==2.14.1+cu130' 'torchvision==0.29.1+cu130' 'torchaudio==2.11.0+cu130'
if ($LASTEXITCODE) {throw 'CUDA PyTorch setup failed'}
& $uv pip install --python $python -r requirements.lock
if ($LASTEXITCODE) {throw 'Dependency setup failed'}
Get-VerifiedAsset 'https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors' $checkpoint '31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b'
Get-VerifiedAsset 'https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/2b7c1b397761bf5bd3cc42e5b39ec99314a75a96/animagine-xl-4.0-opt.safetensors' "$comfy\models\checkpoints\animagine-xl-4.0-opt.safetensors" '6327eca98bfb6538dd7a4edce22484a1bbc57a8cff6b11d075d40da1afb847ac'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/stable-audio-3/resolve/main/checkpoints/stable_audio_3_small_music.safetensors' "$comfy\models\checkpoints\stable_audio_3_small_music.safetensors" 'da85866b11b01d0694d990785f6abbd79c8064df1b0e6f8aea52935e0ef84b64'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/stable-audio-3/resolve/main/checkpoints/stable_audio_3_medium.safetensors' "$comfy\models\checkpoints\stable_audio_3_medium.safetensors" '48d9c65e290e7bcd5194e0633bfc2424a59ee9683f5c2d58762d997b7d8ce0b5'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/stable-audio-3/resolve/main/checkpoints/stable_audio_3_small_sfx.safetensors' "$comfy\models\checkpoints\stable_audio_3_small_sfx.safetensors" 'ed9cf1b6172f1a8c2921a9560c21109ff3239524563ced9dce6dcdef41e2f515'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/stable-audio-3/resolve/main/text_encoders/t5gemma_b_b_ul2.safetensors' "$comfy\models\text_encoders\t5gemma_b_b_ul2.safetensors" '1e1eba25be8872edb0d3c6335c6658fd6388e7b14b60da6e454e404cfcd8150e'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/ace_step_1.5_ComfyUI_files/resolve/main/split_files/diffusion_models/acestep_v1.5_turbo.safetensors' "$comfy\models\diffusion_models\acestep_v1.5_turbo.safetensors" '3f6e0797fad420a39bd33979eb6e840e30989e34a3794e843d23b60ec6e422d7'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/ACE-Step-1.5/resolve/8386d87da92b0a8fbba27d7132e883b8da94dda0/split_files/diffusion_models/acestep_v1.5_xl_sft_bf16.safetensors' "$comfy\models\diffusion_models\acestep_v1.5_xl_sft_bf16.safetensors" '3c05ae268353b3540fb1fd7db4fd77ffbda9802ec641b624e15648e030ecf3ce'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/ace_step_1.5_ComfyUI_files/resolve/main/split_files/text_encoders/qwen_0.6b_ace15.safetensors' "$comfy\models\text_encoders\qwen_0.6b_ace15.safetensors" 'fd4590c82153b8ddb67e15a2e7aaa8afa8b83a858c8a9b82a4831063156aa7a7'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/ace_step_1.5_ComfyUI_files/resolve/main/split_files/text_encoders/qwen_1.7b_ace15.safetensors' "$comfy\models\text_encoders\qwen_1.7b_ace15.safetensors" 'ed63e9247d1f55f3ace04fa11e95b085fc82d459c82c5626f0b2e37b91ebd710'
Get-VerifiedAsset 'https://huggingface.co/Comfy-Org/ace_step_1.5_ComfyUI_files/resolve/main/split_files/vae/ace_1.5_vae.safetensors' "$comfy\models\vae\ace_1.5_vae.safetensors" '6de92e3a862acd287e08b024ac90f0783a8635451b728721a33ff03565bcb2bb'
& $python -c "import torch, soundfile, assets; print(torch.cuda.get_device_name()); print(torch.ones(1,device='cuda'))"
if ($LASTEXITCODE) {throw 'GPU check failed'}
Write-Output 'Ready. For AI assistance, use existing Ollama with gemma4:e4b. Start Asset Studio.cmd.'
