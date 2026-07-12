@echo off
rem Installs the cloned-voice engine (Chatterbox) into a dedicated Python 3.12
rem environment, with GPU PyTorch for NVIDIA Blackwell cards, and pre-downloads
rem the voice model. Fully unattended; progress in engine-install-log.txt.
setlocal
set "SRC=%~dp0.."
set "DATA=%LOCALAPPDATA%\NarratedDeckStudio"
set "LOG=%SRC%\engine-install-log.txt"
mkdir "%DATA%" 2>nul
echo === Voice engine install %date% %time% === > "%LOG%"

rem Chatterbox 0.1.4 pins numpy<1.26, which only has prebuilt wheels up to
rem Python 3.11 — so the engine environment MUST be Python 3.11.
echo [1/6] locating Python 3.11 >> "%LOG%"
py -3.11 -c "print('ok')" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo installing Python 3.11 via winget >> "%LOG%"
  winget install -e --id Python.Python.3.11 --scope user --silent --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
  py -3.11 -c "print('ok')" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo FAILED: Python 3.11 unavailable after install attempt >> "%LOG%"
    exit /b 1
  )
)

echo [2/6] creating engine environment >> "%LOG%"
if exist "%DATA%\venv312\Scripts\python.exe" (
  "%DATA%\venv312\Scripts\python.exe" -c "import sys; exit(0 if sys.version_info[:2]==(3,11) else 1)" >nul 2>&1
  if errorlevel 1 rmdir /s /q "%DATA%\venv312"
)
if not exist "%DATA%\venv312\Scripts\python.exe" py -3.11 -m venv "%DATA%\venv312" >> "%LOG%" 2>&1
set "EPY=%DATA%\venv312\Scripts\python.exe"
"%EPY%" -m pip install --upgrade pip --quiet >> "%LOG%" 2>&1

echo [3/6] installing chatterbox-tts (large download) >> "%LOG%"
rem pkuseg (Chinese-only dependency) has no Windows wheels and fails to build;
rem the English voice model never imports it, so install everything else
rem explicitly and chatterbox itself without dependency resolution.
"%EPY%" -m pip install "numpy>=1.24,<1.26" librosa==0.11.0 s3tokenizer torch==2.6.0 torchaudio==2.6.0 transformers==4.46.3 diffusers==0.29.0 resemble-perth==1.0.1 conformer==0.3.2 safetensors==0.5.3 >> "%LOG%" 2>&1
if errorlevel 1 (
  echo FAILED at dependency install >> "%LOG%"
  exit /b 1
)
"%EPY%" -m pip install chatterbox-tts==0.1.4 --no-deps >> "%LOG%" 2>&1
if errorlevel 1 (
  echo FAILED at chatterbox install >> "%LOG%"
  exit /b 1
)

echo [4/6] upgrading torch for RTX 50-series GPU (cu128) >> "%LOG%"
"%EPY%" -m pip install --upgrade torch torchaudio --index-url https://download.pytorch.org/whl/cu128 >> "%LOG%" 2>&1

echo [5/6] downloading voice model and warming up (several GB) >> "%LOG%"
"%EPY%" -c "import torch; d='cuda' if torch.cuda.is_available() else 'cpu'; print('device:', d, torch.cuda.get_device_name(0) if d=='cuda' else ''); from chatterbox.tts import ChatterboxTTS; m=ChatterboxTTS.from_pretrained(device=d); print('model loaded, sr', m.sr)" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo FAILED at model warmup >> "%LOG%"
  exit /b 1
)

echo [6/6] marking engine ready >> "%LOG%"
echo ready %date% %time% > "%DATA%\venv312\engine-ready.txt"
echo ENGINE READY >> "%LOG%"
exit
