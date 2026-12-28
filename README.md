# Asset Forge | 로컬 게임 에셋 스튜디오

## 다른 PC에 처음 설치하기

현재 설치 스크립트와 실행기는 **Windows x64 + NVIDIA GPU** 환경을 대상으로 합니다. Linux, macOS, AMD GPU는 별도 설치·실행 방식이 필요하며 이 프로젝트에서 검증하지 않았습니다. Codex와 Node.js는 설치하거나 실행하는 데 필요하지 않습니다.

### 준비할 환경과 파일

| 항목 | 준비 사항 |
|---|---|
| 운영체제 | Windows x64, PowerShell 5.1 이상 |
| GPU | CUDA 13.0용 PyTorch와 호환되는 NVIDIA GPU 및 드라이버 |
| 검증한 PC | RTX 5060 Ti 8GB VRAM, RAM 32GB. XL은 RAM과 CPU도 사용하며 곡 길이에 따라 사용량 증가 |
| 저장 공간 | 설치 스크립트가 받는 모델 약 49GB. 별도 Gemma, Python, PyTorch, 다운로드 캐시와 결과물을 위해 **100GB 이상 여유 공간 권장**. 최소 요구량을 실측한 값은 아님 |
| 설치 도구 | Git, curl.exe, PowerShell. Python과 uv는 설치 스크립트가 프로젝트 안에 준비 |
| 로컬 이미지 해석·3D 설계·편곡·가사 | Ollama와 gemma4:e4b 모델을 별도로 준비 |
| 네트워크 | 최초 프로그램·모델 다운로드에 필요. 설치 후 생성은 로컬에서 수행 |

프로젝트의 **현재 수정 사항이 포함된 전체 소스**를 새 PC의 원하는 폴더에 복사하거나 동일한 버전으로 내려받습니다. 예를 들어 D:\dev\local-llm-asset을 사용할 수 있습니다. 아래 명령의 경로는 실제 설치 위치로 바꾸세요.

프로젝트 루트의 모든 .py 파일, setup.ps1, requirements.lock, Asset Studio.cmd, web 폴더, docs 폴더와 README.md를 포함합니다. **.runtime, state, GameAssets 폴더는 Git에서 제외**되므로 저장소만 복제하면 모델·프리셋·생성 기록은 따라오지 않습니다.

### 설치 순서

1. NVIDIA 드라이버, Git과 [Windows용 Ollama](https://ollama.com/download/windows)를 준비하고 Ollama를 실행합니다. PowerShell에서 도구와 GPU가 인식되는지 확인합니다.

   ~~~powershell
   git --version
   curl.exe --version
   nvidia-smi
   ~~~

2. 프로젝트 폴더에서 설치 스크립트를 실행합니다. 아래의 실행 정책 옵션은 이번 PowerShell 프로세스에만 적용됩니다. 직접 확보한 프로젝트 소스인지 확인한 뒤 실행하세요.

   ~~~powershell
   Set-Location -LiteralPath 'D:\dev\local-llm-asset'
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
   ~~~

   스크립트는 uv, Python 3.12.16, 전용 가상환경, CUDA용 PyTorch, requirements.lock의 패키지, 고정된 ComfyUI v0.49.0과 이미지·효과음·음악 모델을 설치합니다. 모델 파일은 SHA-256으로 검사하며 마지막에 CUDA 연산을 확인합니다. 기존 파일의 해시나 ComfyUI 버전이 다르면 중단하므로 오류 내용을 확인하세요.

3. Ollama의 로컬 Gemma 모델을 내려받습니다. 이미 같은 태그가 있으면 목록으로 확인합니다.

   ~~~powershell
   ollama pull gemma4:e4b
   ollama list
   ~~~

   setup.ps1은 Ollama 설치와 Gemma 다운로드를 수행하지 않습니다. 이 모델은 이미지 프롬프트 해석, 한국어 번역, 전신 구도 확인, 3D 캐릭터 설계와 음악 편곡·가사 만들기에 쓰입니다.

4. 프로젝트 폴더의 **Asset Studio.cmd**를 더블클릭합니다. 바탕 화면 바로가기는 설치 스크립트가 자동 생성하지 않으므로 필요하면 이 파일의 바로가기를 만드세요. 브라우저가 열리지 않으면 [대시보드](http://127.0.0.1:8765/)에 접속합니다.

5. 환경 설정에서 ComfyUI와 Gemma 연결을 확인하고 **저장 폴더**를 선택합니다. 새 설치는 프로젝트 안의 GameAssets를 사용합니다. 음악은 **음악 → 프롬프트 → 길이 → 전체 곡 생성**, 노래는 **노래 → 가사 입력 또는 가사 만들기 → 전체 곡 생성**으로 사용합니다. 처음에는 30초 시안으로 새 PC의 처리 시간과 자원 사용량을 확인하는 편이 좋습니다.

설치 후에는 Codex나 터미널을 열지 않고 **Asset Studio.cmd**와 대시보드로 사용할 수 있습니다. 스튜디오가 ComfyUI와 자체 ACE-Step 노드를 준비합니다. 이미 8188 포트에서 다른 ComfyUI를 실행했다면 그 서버에 연결하므로, 프로젝트 전용 ComfyUI를 사용하려면 해당 작업을 마치고 기존 서버를 종료한 뒤 스튜디오를 시작하세요.

### 모델이 설치되는 위치

아래 경로는 모두 **.runtime/ComfyUI/models/** 기준입니다. setup.ps1이 이 파일들을 설치합니다.

| 용도 | 상대 경로 |
|---|---|
| 일반 이미지·반실사·3D 렌더 이미지 | checkpoints/sd_xl_base_1.0.safetensors |
| 애니 스타일 이미지 | checkpoints/animagine-xl-4.0-opt.safetensors |
| 효과음 | checkpoints/stable_audio_3_small_sfx.safetensors |
| Stable Audio 음악 API | checkpoints/stable_audio_3_small_music.safetensors, checkpoints/stable_audio_3_medium.safetensors |
| Stable Audio 텍스트 인코더 | text_encoders/t5gemma_b_b_ul2.safetensors |
| 기본 음악 모델 | diffusion_models/acestep_v1.5_xl_sft_bf16.safetensors |
| Turbo 음악 API | diffusion_models/acestep_v1.5_turbo.safetensors |
| ACE-Step 인코더·음악 기획 | text_encoders/qwen_0.6b_ace15.safetensors, text_encoders/qwen_1.7b_ace15.safetensors |
| ACE-Step 오디오 변환 | vae/ace_1.5_vae.safetensors |

Ollama의 Gemma 모델은 Ollama가 별도로 보관하므로 프로젝트의 .runtime에는 포함되지 않습니다. 현재 음악 구성에는 사용자가 허용한 ACE-Step과 Qwen 구성 요소가 포함됩니다.

### 설치 확인과 문제 해결

프로젝트 폴더에서 다음 명령으로 패키지 의존성과 CUDA 연결을 확인합니다. 새 곡을 생성하지 않습니다.

~~~powershell
.\.runtime\tools\uv.exe pip check --python .\.runtime\venv\Scripts\python.exe
.\.runtime\venv\Scripts\python.exe -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name() if torch.cuda.is_available() else 'CUDA unavailable')"
~~~

대시보드가 실행 중이면 다음 명령으로 서버 상태를 확인합니다.

~~~powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/resources'
~~~

| 증상 | 확인할 사항 |
|---|---|
| 다운로드 오류 | 네트워크 연결과 디스크 여유를 확인하고 setup.ps1 재실행. 해시나 ComfyUI 버전 불일치는 오류에 표시된 파일부터 확인 |
| CUDA 확인 실패 | nvidia-smi의 GPU·드라이버 확인. 설치 스크립트는 CPU 전용 설치를 자동 구성하지 않음 |
| 창이 열리지 않음 | .runtime/studio.log와 8765 포트 확인. 스튜디오를 종료하고 아래 콘솔 명령으로 오류 확인 |
| Gemma 연결 안 됨 | Ollama 실행 상태와 ollama list의 gemma4:e4b 확인 |
| ComfyUI 또는 음악 노드 오류 | .runtime/comfy.log, 8188 포트와 위 모델 경로 확인. 프로젝트 실행기로 시작 |
| 메모리 부족 | 상단 자원 표시 확인, 다른 GPU 앱 종료, 생성 길이 축소. 입력 가능한 최대 길이가 모든 PC에서 성공한다는 뜻은 아님 |

~~~powershell
.\.runtime\venv\Scripts\python.exe studio.py
~~~

verify.py는 실행 중인 서버와 기존 에셋 전체를 읽어 확인하는 유지보수용 검사입니다. 기록이 많으면 오래 걸리므로 새 설치의 간단한 확인에는 위 명령을 사용하세요.

### 기존 PC의 프리셋과 에셋 옮기기

1. 기존 PC의 생성 작업을 마친 뒤 스튜디오를 종료하고 프로젝트 소스, state 폴더와 실제 에셋 저장 폴더를 백업합니다.
2. 새 PC에서 위 설치 절차로 .runtime과 가상환경을 새로 만듭니다. 기존 .runtime/venv와 .runtime/python은 경로가 포함되므로 통째로 복사해 실행하는 방식을 권장하지 않습니다. 다운로드를 줄이려면 기존 .runtime/ComfyUI/models 폴더를 새 프로젝트의 같은 위치로 먼저 복사하고 setup.ps1로 검증·설치합니다. 설치 도구와 라이브러리 준비에는 여전히 네트워크가 필요할 수 있습니다.
3. 설정을 이어 쓰려면 새 스튜디오를 실행하기 전에 state 폴더와 실제 에셋 폴더를 복사합니다. state/config.json은 저장 폴더·프리셋, state/music_concepts는 공통 편곡, state/music_references는 업로드 음원, state의 작업 ID별 JSON과 WebP는 생성 기록과 미리보기입니다.
4. 실행 후 환경 설정에서 새 PC에 **기존에 존재하는 저장 폴더**를 선택합니다. 이전 PC의 state/config.json에 적힌 절대 경로가 새 PC에서도 유효한지 확인하세요.
5. 기존 보관함 기록인 state의 작업 ID별 JSON에는 원본 파일의 절대 경로인 **file**이 들어 있습니다. 새 PC에서도 동일한 경로를 유지하면 기록을 다시 읽을 수 있습니다. 경로가 달라지면 스튜디오를 종료하고 백업한 기록의 file을 새 파일 경로로 수정해야 합니다. 저장 폴더 설정만 바꿔서는 과거 기록이 자동 이동하지 않습니다. 기록 안의 **root**도 새 에셋 루트로 맞춰 두세요.

새로 시작하면서 프리셋만 유지하려면 state/config.json의 **presets** 항목만 새 설정 파일에 옮깁니다. 참고 음원을 사용하는 프리셋에는 state/music_references도 필요합니다. 바탕 화면 바로가기는 새 PC의 **Asset Studio.cmd**를 가리키도록 다시 만드세요.

아래의 설치 내역은 현재 PC에서 확인한 기록입니다. 이번 문서 추가 작업에서는 별도의 새 PC 설치나 전체 모델 재다운로드를 수행하지 않았습니다.

## 실행과 저장 폴더

바탕 화면의 **Asset Forge**를 더블클릭하세요. 프로젝트 안의 **Asset Studio.cmd**도 같은 프로그램을 시작합니다. 이미 실행 중이면 [생성 스튜디오](http://127.0.0.1:8765/)만 다시 엽니다. 두 방식 모두 Codex 없이 사용할 수 있습니다.

- 이 PC에서는 `C:\Users\user\Desktop\dev\local-asset` 아래에 에셋 유형별로 자동 저장합니다. 화면 위쪽의 폴더 이름을 누르면 탐색기가 열립니다.
- 설정 ⚙에서 **저장 폴더**를 선택하거나 기존 폴더의 절대 경로를 입력한 뒤 적용합니다. 새 요청부터 바뀌고, 이미 만든 파일과 진행 중인 요청의 경로는 유지됩니다.
- 브라우저를 닫아도 작업은 계속됩니다. 완전히 종료하려면 대기열을 비운 뒤 **환경 설정 → 로컬 스튜디오 종료**를 누르세요. 스튜디오가 직접 시작한 ComfyUI도 종료합니다. 기존 Ollama는 유지합니다.
- 첫 시작 시 ComfyUI 준비에 약 1분이 걸릴 수 있습니다. 위쪽 GPU 표시를 누르면 모델 연결과 VRAM 여유를 확인할 수 있습니다.

## 여러 창에서 자원 확인하기

대시보드 상단의 고정 막대에서 PC 전체의 GPU·CPU 사용률과 VRAM·RAM 사용량을 확인합니다. 약 1초마다 서버 한 곳에서 측정하며 다른 앱의 사용량도 포함합니다. 창이 좁아 여유 수치가 숨겨지면 창을 넓혀 보세요. 막대를 누르면 현재 값과 최근 60초 동안의 최고값이 표시됩니다. 측정이 끊어지면 숫자 대신 —가 표시됩니다.

- GPU는 연산 활동, VRAM은 그래픽 메모리입니다. VRAM 여유가 적을 때 GPU 사용률이 일시적으로 낮아도 새 모델을 올릴 공간이 부족할 수 있습니다. VRAM 여유는 드라이버가 예약한 메모리도 제외한 값입니다.
- 막대는 사용률 85%부터 주황색, 95%부터 빨간색으로 표시합니다. 메모리 색상은 전체에서 가용량을 뺀 비율 기준입니다. 색상은 참고용이며 작업을 자동으로 차단하지 않습니다.
- 여러 창에서 동시에 요청하면 하나의 대기열에 들어갑니다. 오른쪽 실행·대기 숫자를 누르면 모든 창의 요청을 확인할 수 있습니다. 스튜디오 밖에서 ComfyUI나 Ollama에 직접 보낸 요청은 대기열 숫자에서 제외됩니다.
- 로컬 API의 GET /api/resources 응답에서 gpu·cpu는 %, ram·vram은 바이트 단위입니다. 각 메모리의 Total·Free, 최근 60초 peak, running·queued와 측정 시각 timestamp를 제공합니다. GPU 수집은 이 PC의 NVIDIA NVML 드라이버를 사용합니다.

## 첫 에셋 만들기

1. **이미지**, **효과음**, **음악** 중 하나를 선택합니다. 음악은 [음악 화면](http://127.0.0.1:8765/#music)에서 바로 시작할 수 있습니다. 정확한 원본 설정은 미리보기 아래 **설정 불러오기**를 누르세요.
2. 이미지에서는 만들 대상과 화풍을 한 칸에 적습니다. 효과음에서는 Gemma를 켜면 한국어를 영어로 바꿔 줍니다. 음악은 한국어나 영어로 묘사하면 Gemma가 편곡을 돕습니다. **예시**를 누르면 현재 입력 내용이 샘플 문구로 바뀝니다.
3. 저장 크기, 형식, 수량을 선택합니다. 시드를 비워 두면 매번 달라집니다. **에셋 생성**으로 최대 8개를 순서대로 만듭니다. 첫 시드를 지정하면 하나씩 증가합니다. 대기 중인 작업은 취소할 수 있습니다.
4. **보관함**에서 검색하거나 필터로 찾습니다. 정보 아이콘에서 원문, 사용한 프롬프트나 합성 수치, 시드, 경로를 확인하세요. 회전 화살표는 선택한 결과의 설정으로 새 시드 한 개를 요청합니다. 기존 파일은 유지됩니다. 같은 시드도 라이브러리와 GPU에 따라 결과가 다를 수 있습니다.
5. 생성 버튼 옆 북마크로 현재 설정과 수량을 저장합니다. 매번 다른 결과를 원하면 시드를 비워 저장합니다. 다운로드는 브라우저 다운로드 폴더에 추가 복사본을 만듭니다.

### 이미지와 3D 캐릭터

[대시보드](http://127.0.0.1:8765/)의 **이미지**에서 **그림 · 자동**, **3D 렌더**, **모델 · GLB** 중 하나를 선택합니다. 그림과 렌더는 PNG 또는 WebP, 모델은 회전할 수 있는 GLB로 저장합니다. 출력 방식을 전환해도 프롬프트와 연결한 원화가 유지됩니다.

같은 캐릭터를 여러 번 만들 때는 먼저 정면 전신 원화 한 장을 고르세요.

1. **＋ 참고 이미지**로 PNG·JPEG·WebP 정지 그림을 올리거나, 보관함에서 원화를 열고 **현재 그림 사용**을 누르세요. 업로드 한도는 32MB와 2,500만 화소입니다. 투명한 부분은 흰색으로 합성합니다.
2. **3D 렌더**에서 바꿀 재질이나 조명을 적으세요. 그림을 연결했으면 입력을 비워도 됩니다. **원본 유지**를 높이면 구도와 색이 더 유지되고 낮추면 변형이 커집니다. 기본값은 그림 58%, 3D 렌더 40%입니다. 이 수치는 변환 강도를 조절합니다.
3. 같은 원화가 연결된 상태에서 **모델 · GLB**로 바꾸면 Gemma가 원화와 요청을 함께 읽고 사람형 입체 부품을 설계합니다. **해제**는 현재 편집기에서 연결을 끊습니다. 프리셋과 재생성을 위해 복사한 원화는 프로젝트의 `state/image_references`에 남습니다. 다른 PC로 옮길 때 이 폴더도 함께 복사하세요.

| 원하는 결과 | 프롬프트 예시 |
|---|---|
| 2D 전신 원화 | 성인 여성 별빛 마법사 한 명, 은빛 단발과 청록색 눈, 남색 코트와 갈색 부츠, 전신, 일본 애니 게임 원화, 정교한 선과 셀 채색, 아이보리 배경 |
| 반실사 인물 | 은발 성인 기사의 상반신, 청록색 갑옷과 흰 망토, 반실사 게임 일러스트, 서늘한 아침빛 |
| 입체감 있는 이미지 | 은발 마법사 전신, 갈색 장화, 지팡이, 스타일라이즈드 3D 게임 캐릭터 렌더, 부드러운 스튜디오 조명, 단색 배경 |
| 실제 GLB | 은색 단발머리와 청록색 눈, 남색 로브와 하늘색 목도리, 금색 장식, 초승달 지팡이와 뾰족한 모자를 쓴 SD 마법사 |
| 게임 배경 | 비가 갠 항구 도시의 골목, 가로형 16:9 배경, 연보라색 수채화, 인물 없음 |

**그림 · 자동**은 프롬프트에 맞춰 일본 애니·셀 채색에는 Animagine XL 4.0 Opt, 일반 그림·반실사에는 SDXL Base를 사용합니다. 캐릭터 이름과 작품명, 외형 단서를 구도 지시보다 앞에 둡니다. 배경, UI, 아이콘, 픽셀 스프라이트, 마법 이펙트도 같은 입력란에서 요청합니다. Gemma를 끄면 영어 입력을 권장하며 전신 검사도 생략됩니다.

**3D 렌더**는 SDXL이 조명과 입체 재질을 표현한 PNG 또는 WebP입니다. 애니 캐릭터의 경우 연결된 원화가 없으면 Animagine으로 먼저 그립니다. 변환 단계에서는 평면 화풍 지시를 덜어내고 재질·음영·반사광을 우선합니다. Gemma가 캐릭터를 평면 그림으로 판정하면 한 번 더 시도할 수 있습니다. 직접 조절한 원본 유지 값은 재시도 때도 유지합니다. 모델의 실제 형상을 그대로 렌더하려면 아래의 **현재 각도 PNG 저장**을 사용하세요.

한 명의 캐릭터는 정면 전신이 기본입니다. 특정 구도나 역동적인 동작, 참고 이미지가 있으면 이를 우선합니다. Gemma는 새 인물 원화에서 머리와 발의 잘림, 정면 구도, 주요 외형 단서와의 뚜렷한 차이를 확인합니다. 문제가 있으면 한 번 더 그리고 구도와 외형이 잘 맞는 쪽을 선택합니다. 자동 검사는 틀릴 수 있으며 원작의 설정 자료를 조회하지 않습니다.

**같은 프롬프트의 최근 원화 연결**은 렌더와 GLB에서 기본으로 켜집니다. 같은 저장 폴더에서 프롬프트가 같은 최근 그림 또는 렌더의 기준 원화를 찾습니다. 그림 → 렌더 → GLB 순으로 대기열에 넣어도 앞 작업이 끝난 뒤에 찾습니다. 직접 연결한 이미지가 우선입니다. **생성 정보 → 자동 연결 원화 보기**에서 사용한 그림을 확인하세요. 새 원화를 쓰려면 연결을 끄거나 Python에서 `auto_reference=False`로 지정하세요. 일괄 렌더는 한 묶음 안에서 첫 원화를 공유합니다.

**출력 크기**를 직접 지정하면 해당 값이 우선입니다. 자동에서는 프롬프트에 `1080×1920`, `16:9`, `세로형 4K` 등을 적을 수 있습니다. 생략하면 참고 이미지 크기나 대상의 구도에 맞춥니다. 기본 전신은 768×1344, 긴 무기는 832×1216, 날개와 공중 동작은 896×1152, 날개를 활짝 펼친 모습은 1024×1024를 기본으로 그립니다. 4K는 약 100만 화소로 그린 원화를 긴 변 3840px에 맞춰 확대합니다.

**기존 캐릭터의 화면비만 바꾸려면** 보관함에서 원화를 열고 **그림 · 자동 → 현재 그림 사용 → 원화 고정 · 배경만 확장**을 켜세요. 출력 크기를 고르고 생성합니다. 풍경 설명은 생략할 수 있습니다. 기존 그림을 비율대로 맞추고 여유 공간이 좌우에 생기면 좌우 풍경을, 위아래에 생기면 위아래 풍경을 이어 그립니다. 중앙에는 원화를 다시 합성하고 경계만 부드럽게 섞습니다. 아주 작은 차이는 가장자리 픽셀로 채웁니다. 배경 확장은 추가 GPU 시간이 들고 경계에 걸친 장식이나 무늬는 어긋날 수 있습니다.

새 전신과 참고 그림도 같은 방식으로 화면비에 맞춥니다. 배경 투명화를 켜면 남는 영역은 투명하게 유지합니다. **고급 설정 → 확대할 때 선명도 보정**은 확대 저장 시에만 작동합니다. 원화 고정, 투명 이미지와 픽셀 아트에는 적용하지 않습니다. Python에서는 `image_refine=False`로 끌 수 있습니다. 픽셀 아트는 최근접 보간을 씁니다. PNG와 픽셀 아트 WebP는 무손실, 일반 WebP는 품질 95로 저장합니다. ComfyUI 기본 설정은 한 장씩 28단계이며 8~50단계를 지원합니다.

**모델 · GLB**는 체형과 턱선, 눈매, 헤어, 귀, 리본·보닛·왕관, 상의와 치마·바지, 소매, 앞치마, 박쥐·깃털 날개, 손 장비를 조합합니다. 기존 VRM의 기본 의상과 얼굴은 사용하지 않습니다. 같은 부품과 체형을 선택하면 같은 형상이 나올 수 있습니다. 지원하지 않는 세부 장식이나 보이지 않는 뒷면은 단순화하며, 원화의 임의 형상을 정확하게 복원하거나 원화의 텍스처를 옮기는 기능은 없습니다.

GLB는 재질과 메시가 들어 있는 정적 glTF 2.0 파일입니다. 리깅과 애니메이션은 포함하지 않습니다. 브라우저에서 드래그로 회전하고 휠로 확대합니다. **현재 각도 PNG 저장**은 화면에 보이는 모델과 시점을 그대로 사용해 긴 변 2048px의 투명 PNG를 GLB 옆에 저장합니다. WebGL을 사용할 수 없으면 썸네일만 표시됩니다. Blender나 glTF를 지원하는 게임 엔진에서 열 수 있습니다. 기존 [VRM 편집기](http://127.0.0.1:8765/avatar)는 별도 기능입니다. 새 그림은 저장 폴더의 `image`, 모델은 `model`에 저장됩니다.

배경 투명화는 가장자리와 연결된 단색 영역을 제거합니다. 한가운데 놓인 피사체와 충분한 흰 여백이 유리합니다. 마법 이펙트는 검정 배경과 발광 정도를 이용해 알파를 만듭니다. 체크무늬 위에서 외곽선과 잔상을 확인하세요. 스프라이트는 정지 이미지이며 프레임 일관성, 정확한 UI 글자나 버튼 여백을 보장하지 않습니다.

### 오디오

| 유형 | API 값 | 조절 항목 |
|---|---|---|
| 공격, 마법, 폭발 | attack, magic, explosion | 0.2~10초, 시드, WAV 또는 OGG |
| 배경음악, 노래 | music | ACE-Step 10~1,000초(16분 40초), 기본 120초, 48kHz 스테레오 WAV |

대시보드의 음악은 ACE-Step 1.5 XL SFT, 효과음은 Stable Audio 3 Small SFX로 생성합니다. API에서 Stable Audio 음악을 선택하면 120초까지 Small Music, 그보다 길면 Medium으로 44.1kHz 스테레오 파일을 만듭니다.

#### 참고 음원으로 만들기

[음악 화면](http://127.0.0.1:8765/#music)에서 **참고 음원 업로드**를 누르거나 파일을 그 영역에 끌어 놓습니다. 직접 만든 곡이나 사용 권한이 있는 음원을 선택하세요. 기존 ACE-Step 결과의 **이 곡 참고**로도 연결할 수 있습니다. 배경음악과 노래에서 같은 방식으로 사용합니다.

| 원하는 결과 | 선택과 사용법 |
|---|---|
| 비슷한 소리의 새 곡 | **음색 참고**에서 재생 막대를 원하는 곳으로 옮기고 **현재 위치부터 참고**를 누릅니다. 해당 지점부터 최대 30초를 사용합니다. 짧으면 분석할 때만 반복합니다. 영향도는 기본 80%이며 음색 정보의 반영 강도입니다. 길이와 루프는 별도로 지정합니다. |
| 원본의 전개를 살린 편곡 | **원곡 편곡**을 선택하고 바꿀 악기와 분위기를 적습니다. 10초 이상 원본의 오디오 코드를 사용하며 전체 곡은 원본 길이에 맞춥니다. 30초보다 길면 도입 30초만 먼저 시도할 수 있습니다. 이 모드에서는 별도 음악 기획, 기획 비교, 루프 처리를 끕니다. |

노래에는 가사를 직접 넣거나 **가사 만들기**를 사용합니다. 업로드한 곡에서 가사나 BPM을 자동 추출하지 않습니다. 원곡의 BPM과 조성을 알면 프롬프트에 적어 주세요. 영향도 100%도 음색이나 목소리가 똑같이 재현된다는 뜻은 아닙니다. 편곡은 원본 선율이 남을 수 있습니다.

WAV · MP3 · FLAC · OGG, 모노 또는 스테레오, 1~1,000초, 최대 256 MB를 지원합니다. PC 안에서만 48 kHz 스테레오 WAV로 변환해 `state/music_references/`에 저장합니다. **해제**하면 현재 작업에서만 분리합니다. **보관함**에서 다시 선택하거나 참고용 복사본을 삭제할 수 있습니다. 삭제하면 해당 음원을 사용한 프리셋과 재생성에서 다시 연결해야 합니다. 원본과 완성된 곡은 유지됩니다.

#### 곡 설정과 결과 확인

**같은 게임의 배경음악과 노래를 함께 만들 때**는 프롬프트와 변주 번호를 그대로 두고 모드만 바꾸세요. BPM, 조성, 박자와 악기, 리듬, 전주의 연주 방향을 공유합니다. XL 배경음악은 악기와 구간 지시로 직접 생성하고, 노래는 가사를 배치하기 위해 1.7B 음악 기획을 거칩니다. 두 모드에서 실제 전주와 선율은 다를 수 있습니다. 같은 전개가 중요하면 사용 권한이 있는 기존 곡을 **이 곡 참고 → 원곡 편곡**으로 연결하세요.

| 원하는 변화 | 방법 |
|---|---|
| 같은 설정에서 새 시도 | **재생성** 화살표로 연주 시드를 바꿉니다. 직접 생성에서는 선율도 바뀔 수 있습니다. |
| 같은 분위기에서 다른 멜로디 탐색 | **다음 변주**로 배경음악의 연주 시드 또는 노래의 기획 시드를 바꿉니다. 왼쪽 화살표로 이전 번호에 돌아갈 수 있습니다. |
| 장르나 주 악기, 도입부 변경 | 프롬프트를 수정합니다. 새로운 공통 편곡이 만들어집니다. |

음악 기획을 켠 25초 이상 곡에서 전주가 있으면 템포에 따라 최대 8초의 전주를 공통으로 기획하고, 그 뒤를 각 버전의 가사와 길이에 맞춰 이어갑니다. 가사 첫 부분에 빈 `[Intro]` 다음 `[Verse]`를 두면 전주를 공유합니다. 가사가 `[Verse]`로 바로 시작하거나 프롬프트에서 전주를 생략한 경우, 직접 곡 구성을 지정한 경우, 원곡 편곡과 지속음 중심의 곡에는 공통 전주를 강제하지 않습니다. 연주와 음색, 가사에 따른 선율은 달라질 수 있습니다. 30초 시안은 전체 곡의 앞 30초와 정확히 일치하지 않을 수 있습니다.

**배경음악**은 주선율을 맡을 악기, 리듬과 분위기를 적습니다. 노래 설명을 재사용하면 보컬·발음 지시를 걸러 내고 악기가 주선율을 맡도록 요청합니다. 길이에 맞춰 주제, 변주, 대비되는 구간과 재등장을 구성합니다. 직접 쓴 `[Intro - soft harp]` 같은 구간 표시가 우선입니다. 게임용 반복 재생을 선택하면 끝과 시작을 겹쳐 연결합니다.

**노래**는 가사를 직접 쓰거나 **가사 만들기**로 로컬 Gemma의 초안을 받아 수정합니다. 프롬프트는 4,000자, 가사는 12,000자까지 입력할 수 있습니다. 원하는 위치에 `[Verse]`, `[Chorus]`, `[Bridge]` 등을 적으면 해당 순서대로 강약과 반주를 계획합니다. 표시가 없을 때는 빈 줄로 구분한 단락과 반복되는 단락을 참고합니다. 가사 행은 재작성하지 않으며 줄 끝의 마크다운 줄바꿈 기호는 제거합니다. 가사가 길이에 비해 많거나 적으면 모델이 일부를 생략하거나 반복할 수 있습니다.

가사 아래 **초/행**은 전체 길이를 구간 표시와 빈 줄을 제외한 가사 행 수로 나눈 값입니다. BPM을 지정했고 가사에 비해 길이가 짧으면 **한 행에 두 마디씩 여유 있게** 버튼으로 길이를 바꿀 수 있습니다. 132 BPM, 4/4박자에서 가사 48행에 두 마디씩, 빈 전주·간주 두 개·마무리에 네 마디씩 배정하면 약 3분 24초입니다. 호흡을 잡기 위한 추정치이며 버튼을 누르기 전에는 길이가 바뀌지 않습니다.

로컬 Gemma가 구간별 연주 지시를 정리합니다. 상세한 영어 프롬프트는 원문의 장르와 악기, 화성, 녹음 질감을 우선합니다. 예를 들어 UK 개러지와 드림 팝을 섞은 노래 설명을 배경음악에 쓰면 투스텝 리듬을 유지하고 보컬 선율을 전자피아노 등 요청에 있는 악기로 넘기도록 지시합니다. 특정 악기를 원하면 ‘electric piano lead’처럼 주선율 담당 악기를 명시하세요. [ACE-Step 공식 프롬프트 가이드](https://github.com/ACE-Step/ACE-Step-1.5/blob/main/docs/en/Tutorial.md)

노래는 가사 행 수와 같은 가사가 돌아오는 위치를 편곡에 반영합니다. 두 번째 후렴은 들어오는 박자와 응답의 길이를, 마지막 후렴은 음역과 끝맺음을 달리하도록 지시합니다. 가사에 비해 곡이 길면 기존 간주에서 악기 연주를 더 길게 요청합니다. 직접 적은 세부 지시는 유지합니다. 가창 결과는 모델에 따라 달라지며 음절이 늘어나거나 반복될 수 있습니다.

리듬이 뚜렷한 배경음악은 길이, 박자, BPM으로 구간 수를 정합니다. 장르에 따라 당김음, 악센트, 악기가 서로 응답하는 방식을 바꾸고 같은 곡 안에서도 주제의 재등장 방식에 변화를 줍니다. 직접 적은 구간 구성이 우선입니다. 특정 시대의 음색이 필요하면 원하는 악기와 녹음 질감을 함께 적으세요.

**피아노와 트럼펫이 주고받는 유로비트 예시**

4/4 유로비트에서 두 악기와 `call-and-response` 또는 `counterpoint`를 지정하면, 두 악기가 주제를 주고받고 두 번째 후렴에서 연주를 달리하도록 편곡합니다. 긴 배경음악은 요청한 솔로를 마지막 후렴 앞에 한 번 배치합니다. 노래는 가사에 있는 간주 위치를 따릅니다. 솔로 위치를 따로 지정하려면 `[Solo - piano]`처럼 적으세요. **생성 정보**에서 모델에 보낸 구간 지시를 확인할 수 있습니다.

아래 문구는 배경음악에 바로 쓸 수 있습니다. 같은 설정으로 노래도 만들려면 마지막 줄을 포함해 두 모드에 동일하게 입력하고, 노래 모드에서 가사를 추가하세요. 배경음악에서는 보컬의 리듬과 호흡을 악기에 넘깁니다.

```text
Japanese fantasy eurobeat, 172 BPM, melodic J-pop chorus, jazz fusion harmony, the exhilaration of flying through a starlit sky.
Four-on-the-floor kick, funky syncopated electric bass, light cosmic synth arpeggios. A cascading piano pickup introduces a bright retro MIDI trumpet lead with a short ascending hook.
Piano and trumpet call-and-response, space between phrases, seventh and ninth chords, chromatic transitions. The second chorus adds a piano counterline. One virtuosic piano solo leads into a soaring final return of the opening hook.
Polished modern production, crisp piano attacks, smooth brass highs, distinct bass and kick.
Youthful confident female Japanese vocals, rhythmic vocal hooks, spacious vocal phrasing.
```

**30초 시안**으로 악기 음색을 먼저 확인하세요. **전체 곡 생성**과 같은 ACE-Step XL SFT 모델과 샘플링 설정을 사용합니다. 새 작업은 기본 50단계, APG 강도 7, shift 3으로 생성합니다. 기존 프리셋에 저장된 강도는 불러올 때 유지됩니다. 길이를 바꾸면 곡의 구성과 선율도 달라질 수 있습니다. 결과는 저장 폴더의 music 아래에 기록됩니다. XL은 약 10GB의 가중치를 읽으므로 이 PC의 8GB GPU에서는 CPU와 RAM을 함께 사용합니다. [XL SFT 권장 설정](https://huggingface.co/ACE-Step/acestep-v15-xl-sft-diffusers)

**생성 정보**에서 실제 전달한 설명과 보정 전후의 고역 비중을 확인할 수 있습니다. 밝은 악기나 타격음을 요청했는데 활성 구간 대부분에서 고역이 약하면 결과 아래에 안내가 뜹니다. **같은 시드로 다른 편곡 생성**을 누르면 1.7B 기획 모델의 사용 여부를 바꿔 별도 WAV 또는 OGG로 저장합니다. 완료 후 두 버전을 같은 재생 위치에서 전환할 수 있습니다. 이 기능은 생성 정보에서도 사용할 수 있습니다.

기존 ACE-Step 결과 두 개를 비교하려면 `http://127.0.0.1:8765/?compare=첫번째작업ID&compare=두번째작업ID#music`을 엽니다. 파일 이름에서 마지막 밑줄 다음의 16자리가 작업 ID입니다. 버전 B가 먼저 열리며 재생 중 버전을 바꾸면 위치와 플레이어 음량이 유지됩니다.

API에서 `music_planner`를 생략하면 XL 배경음악은 직접 생성하고, 노래와 Turbo는 음악 기획을 사용합니다. `True` 또는 `False`로 직접 선택할 수 있습니다. 원곡 편곡에서는 항상 원본의 코드를 사용합니다. 대시보드와 같은 `ai=True` 자동 XL 배경음악은 시드를 따로 지정하지 않으면 프롬프트와 변주 번호로 연주 시드를 정합니다. 같은 조건의 새 곡을 원하면 변주 번호를 바꾸세요. 이전 대시보드 결과는 설정을 불러오거나 재생성할 때 새 기본값을 적용하며, 의도적으로 만든 A/B 결과의 기획 설정은 유지합니다.

XL에서 60초 이상 음악을 기획할 때 0.8초 단위 코드의 전체 중복률과 12초 구간 안에서 짧은 패턴이 이어지는 정도를 확인합니다. 중복률 10% 또는 구간 내 유사도 82%에 도달하면 기획 초안 하나를 더 만들어 두 기준을 종합해 고릅니다. 선택한 초안만 음원으로 합성합니다. 이 수치는 가사나 멜로디를 인식한 결과가 아닙니다. 드론, 앰비언트 등 지속적인 질감을 의도한 요청은 검사에서 제외합니다.

곡에 표시한 BPM은 모델에 전달한 **설정값**입니다. BPM을 지정한 24초 이상 곡에서는 최대 다섯 곳의 12초 구간을 분석합니다. 반복되는 소리의 시작점이 뚜렷하면 **생성 정보**에 박동 후보를 표시합니다. 한 박자를 둘이나 넷으로 세거나 반주 리듬을 잡을 수 있습니다. 속도나 음높이를 강제로 바꾸지 않습니다.

생성 정보의 **10초 구간 변화**는 이웃한 두 구간에서 저음·중음·고음 등 9개 대역에 분포한 에너지 비율이 얼마나 달라졌는지 보여 줍니다. **세 음높이 집중도**는 66~1480 Hz 사이에서 가장 강한 주파수가 자주 등장하는 세 음높이에 속한 구간의 비율입니다. 반주와 배음도 포함되므로 실제 선율과 다를 수 있습니다.

**좌우 상관계수**가 음수면 모노 재생에서 일부 소리가 약해질 수 있습니다. 30초 중 27초 이상 같은 음높이 근처의 좁은 대역에 에너지가 집중되면 지속음 안내가 표시됩니다. 자동 XL 배경음악에서 지속음과 좌우 상쇄(상관계수 −0.1 미만)가 함께 감지되면 연주 시드를 바꿔 한 번만 더 생성합니다. 이 경우 생성 시간이 늘어나며 **생성 정보**에 재시도 사실과 최종 시드가 표시됩니다. 참고 음원, 직접 지정한 기획 방식, 의도적인 드론·앰비언트에는 이 재시도를 적용하지 않습니다. 수치로 곡의 완성도나 장르 일치 여부를 판단할 수는 없습니다.

음악 후처리는 22 Hz 부근의 초저음과 강한 15.75 kHz 간섭음을 정리하고 과한 저역을 최대 4dB 줄입니다. 8~16 kHz에서 잡음처럼 넓게 퍼진 고역이 강하게 이어지면 양쪽 채널의 고역을 최대 1.5dB 낮춥니다. 고역 에너지 비중이 4% 이상인 곡에서는 3.5~7.5 kHz가 중역에 비해 지속적으로 튀는 구간을 최대 2dB 낮춥니다. 두 보정 모두 짧은 타격음만으로는 작동하지 않습니다. 로파이·카세트 같은 질감을 지정하면 이 고역 보정을 건너뜁니다. API에서는 `music_master=True`로 후처리를 켭니다.

**노래의 보컬**은 음악 기획을 유지하면서 최종 합성 단계에서 반주보다 조금 앞으로 나오도록 요청합니다. 후처리에서는 스테레오 중앙의 300~4,000 Hz를 최대 1.2 dB 높입니다. 목소리와 같은 위치에 있는 악기도 함께 강조될 수 있습니다. 배경음악에는 이 보정을 적용하지 않습니다. 의도적으로 먼 목소리를 원하면 프롬프트에 “보컬을 멀리”라고 적어 주세요.

효과음에는 소리의 원인과 시간 순서(바람, 충돌, 파편, 잔향)를 묘사합니다. 이 PC에서 소수 길이 조건이 일정한 DC 신호를 발생시키는 문제가 확인되어 모델에는 정수 초를 전달하고 요청 길이로 자릅니다. 비정상 신호는 검출하고 최대 두 번 재시도합니다. 공격 효과음은 저역의 불필요한 소리를 줄이고 고역을 약하게 보강합니다. 이전에 오류가 확인된 파일은 보관함에서 재생성 안내를 표시합니다.

음악에는 장르, 악기, 리듬, 분위기, 도입·전개·마무리를 구체적으로 적습니다. BPM은 프롬프트의 참고값이므로 정확한 박자를 보장하지 않습니다. 긴 곡은 더 많은 RAM과 VRAM이 필요합니다. 180초 초과 ACE-Step 음악과 Stable Audio Medium은 메모리 부담을 줄이기 위해 오디오 디코딩을 겹치는 구간으로 나눠 수행합니다. ACE-Step의 1,000초는 설치된 생성 노드의 입력 상한입니다. 이 PC에서 최대 길이의 생성 성공과 품질은 검증하지 않았습니다. 1,000초를 전부 사용하면 루프 연결용 여유가 없어 시작과 끝에 짧은 페이드만 적용합니다. PCM 16비트 WAV 또는 작은 OGG Vorbis로 저장합니다.

모델은 [ComfyUI용 공식 배포본](https://huggingface.co/Comfy-Org/stable-audio-3)을 사용하며 오디오 모델 총 용량은 약 14.95GB입니다. Stability AI Community License는 연 매출 100만 달러 미만의 적격 사용자가 상업적으로 무료 사용하려면 등록하도록 요구합니다. [라이선스 및 등록](https://stability.ai/license). 텍스트 인코더 T5Gemma는 [Gemma 이용약관](https://ai.google.dev/gemma/terms)을 따릅니다. 상업적 출시 전 해당 조건을 확인하세요.

## 설치 내역과 이용 조건

2026-12-23 확인한 PC는 Ryzen 5 7500F, RAM 약 32GB, GeForce RTX 5060 Ti 8GB(8151MiB), 드라이버 610.88입니다. C 드라이브 여유는 설치 전 약 214GiB, 설치 후 약 202GiB였습니다. 다른 프로그램의 사용량도 포함한 시점별 측정입니다.

| 구성 | 출처와 조건 | 선택 근거 |
|---|---|---|
| SDXL Base 1.0 | Stability AI [모델 카드](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) · [CreativeML Open RAIL++-M](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md) | 6.94GB 체크포인트, 동적 VRAM 관리, 추가 Refiner 없이 실행. 1280×768 26단계 첫 ComfyUI 처리 약 17초 |
| Animagine XL 4.0 Opt | Cagliostro Research Lab [모델 카드](https://huggingface.co/cagliostrolab/animagine-xl-4.0) · [CreativeML Open RAIL++-M](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md) | 6.94GB 체크포인트. 애니 원화용으로 선택하며 SDXL과 같은 용도 제한이 적용됩니다. RTX 5060 Ti 8GB에서 832×1216 전신 이미지 생성 확인 |
| Gemma 4 E4B Q4_K_M | Google DeepMind [Ollama 배포본](https://ollama.com/library/gemma4:e4b) · [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) | 기존 로컬 설치 6.6GB 사용. 음악 편곡·가사 문맥 8192, 기본 문맥 3072. 응답 후 언로드 |
| ComfyUI v0.49.0 | [공식 저장소](https://github.com/Comfy-Org/ComfyUI) · GPL v3 계열, 원문은 .runtime/ComfyUI/LICENSE | 독립 로컬 프로세스. 커스텀 노드는 프로젝트의 assetforge_ace.py만 허용 |
| Python 3.12.16, PyTorch 2.14.1+cu130 | 전용 가상환경, 나머지 버전은 requirements.lock | 기존 전역 Python 설정을 바꾸지 않음 |

위 모델은 중국 개발 모델을 제외하고 선정했습니다. SDXL은 상업용 게임의 에셋 제작에 사용할 수 있으며 라이선스 5·6항과 부록 A의 사용 제한이 적용됩니다. 불법적인 사용과 타인 피해, 사칭·허위정보 등 금지 용도를 확인하세요. Stability AI는 해당 조항의 범위에서 출력물 권리를 주장하지 않으며 사용자가 결과와 이용에 책임집니다. 모델과 도구 자체를 배포하거나 서비스를 제공하면 추가 의무가 있습니다. 게임에는 검수한 결과 파일만 포함하는 구성을 권장합니다. 모델 이용 허락이 특정 출력물의 독점권이나 타인 권리의 비침해를 보장하지 않습니다. 출시 전 기존 캐릭터, 상표, 음악과의 유사성 및 유통 플랫폼 표시 요건을 확인하세요.

## 로컬 구성

- `image_plan.py`가 구도·모델 선정, 원화 변환, 전신 검사와 크기 조절을 처리합니다. `image_reference.py`가 로컬 참고 파일을 관리합니다. `character_model.py`와 `character_shapes.py`가 정적 GLB를 만들며 `web/model-view.js`는 로컬 Three.js로 표시합니다.

- 브라우저와 Python API는 `127.0.0.1:8765`, [ComfyUI](http://127.0.0.1:8188/)는 `127.0.0.1:8188`, Ollama는 `127.0.0.1:11434`를 사용합니다. 외부에 포트를 전달하지 마세요. 로컬 API는 별도 인증이 없습니다.
- 프로그램은 이 세 주소만 이용합니다. ComfyUI를 `--offline --disable-all-custom-nodes --whitelist-custom-nodes assetforge_ace.py`로 시작하고 Hugging Face 오프라인 옵션을 설정합니다. 전용 엔진 시작 시 프로젝트의 `assetforge_ace.py`가 자동 동기화됩니다. 노드 수정 후에는 작업을 마치고 스튜디오를 종료한 다음 Asset Studio.cmd로 다시 시작하세요. 설치에는 네트워크가 필요합니다. 생성 시 외부 토큰, 유료 API, 클라우드 GPU는 필요하지 않습니다.
- `engine.py`는 Ollama 호출과 ComfyUI 워크플로를 처리합니다. `assets.py`는 요청 검증, 후처리와 파일 저장을 맡습니다. `neural_audio.py`는 Stable Audio 3의 오디오 생성과 변환을 맡고 `studio.py`는 API와 단일 작업 큐를 실행합니다. `web/`은 외부 CDN이나 빌드 단계가 없는 UI입니다.
- 생성한 파일은 `<저장 폴더>/<유형>/<유형>_<작업 ID>.<확장자>`로 저장됩니다. `state/config.json`에 경로·프리셋, `state/<ID>.json`에 설정·프롬프트·워크플로 또는 악보, `state/<ID>.webp`에 미리보기가 있습니다. 원본 파일을 옮기면 재시작 시 보관함에서 빠집니다. 외부 파일을 자동 수집하지 않습니다.

## Codex 및 Python 자동화

스튜디오를 먼저 실행합니다. 아래 코드를 프로젝트 루트에서 사용하면 완료된 경로가 반환됩니다.

```python
from generate import generate

for filename in generate('image', '달빛을 담은 푸른 물약 한 병, 게임 아이콘',
                         count=3, width=256, height=256, format='webp', alpha=True):
    print(filename)

print(list(generate('image', '은발의 성인 기사 한 명, 전신, 청록색 갑옷, 일본 애니 셀 채색')))
print(list(generate('model', '은발의 엘프 기사, 청록색 갑옷, 금색 왕관과 검')))

print(list(generate('music', '빠른 단조의 공중전, 현악기와 타악기, 변화하는 멜로디',
                    ai=True, music_master=True, bpm=152, music_seconds=120, sound='wav')))
```

새 그림은 `kind='image'`, 정적 GLB는 `kind='model'`로 요청합니다. 기존 스크립트의 character, sprite, icon, effect, background, ui 값도 계속 받습니다. GLB에는 로컬 Gemma가 필요합니다. 그림의 구도 정보는 `details.image_plan`, GLB 부품과 색은 `details.plan`에 있습니다.

같은 원화를 3D 렌더 이미지와 정적 모델에 재사용할 수 있습니다. `image_strength`는 원화 유지 정도로 0.15~0.90 사이에서 지정합니다. GLB에서는 부품을 선택하므로 이 값이 적용되지 않습니다.

```python
from generate import generate, upload_image

art = upload_image('character.png')
print(list(generate('image', '밤하늘과 도시의 불빛', image_reference=art,
                    extend_only=True, width=1920, height=1080)))
print(list(generate('image', '원본 의상과 얼굴 유지, 스튜디오 조명', render_3d=True,
                    image_reference=art, image_strength=.58, width=1080, height=1920)))
print(list(generate('model', '원화에 맞는 체형과 색상, 정면', image_reference=art)))
```

음악 API에서는 `ai=True`로 대시보드와 같은 로컬 편곡을 적용합니다. 생략하면 기본 구성과 입력 설명을 사용합니다. `lyrics`를 지정하면 노래가 됩니다. `music_variation`은 1부터 시작하는 변주 번호이고 `seed`는 연주 시드입니다. `POST /api/music-plan`은 음원을 생성하지 않고 저장된 공통 편곡이 있으면 적용해 반환합니다. 없으면 초기 설정만 반환합니다. 최종 설명과 구간 구성은 완료된 작업의 `details.prompt`와 `details.music_plan.lyrics`에 있습니다.

공통 편곡은 `state/music_concepts/`에 JSON으로 저장합니다. 프롬프트, 지정한 BPM과 조성, 박자가 같은 작업에서 재사용합니다. 이 폴더에는 가사 본문이나 오디오를 저장하지 않습니다. 다른 PC로 옮길 때 참고 음원과 함께 백업하세요.

참고 음원 ID는 한 번 받아 여러 작업에서 재사용할 수 있습니다. 원곡 편곡은 `reference_mode='cover'`로 설정하고 `music_seconds`를 생략하면 원본 길이를 사용합니다.

```python
from generate import generate, upload_reference

ref = upload_reference('my_track.wav')
print(list(generate('music', '피아노와 현악기가 교대로 연주하는 경쾌한 전투 음악',
                    ai=True, music_master=True, reference_id=ref, reference_mode='timbre',
                    reference_start=0, reference_strength=0.8, music_seconds=120)))
```

`POST /api/music-reference`에 `application/octet-stream` 본문과 URL 인코딩한 파일명 헤더 `X-Asset-Name`을 보내면 `id`, `name`, `seconds`가 반환됩니다. `GET /api/state`의 `references`에서 보관함 ID를 찾을 수 있습니다.

HTTP 클라이언트는 `Content-Type: application/json`으로 `POST /api/jobs`에 요청합니다. 예시는 아래와 같습니다.

```json
{"kind":"magic","prompt":"얼음이 깨지며 퍼지는 높은 종소리","ai":true,"duration":1.8,"sound":"wav","count":2,"seed":42}
```

반환된 `ids` 각각에 대해 `GET /api/jobs/<ID>`를 조회합니다. `status`는 queued, running, done, error, cancelled 중 하나입니다. 성공 시 `file`은 절대 경로이며 `GET /file/<ID>`로 내려받을 수 있습니다. 실패 이유는 `stage`에 있습니다. `GET /api/state`에서 모델 상태와 프리셋을 확인합니다. 재생성은 기존 작업의 `spec`을 복사하고 `seed`를 null로 바꾼 후 다시 제출합니다. API에서 이미지 크기를 생략하면 원래 생성 해상도로 저장합니다. 전체 옵션은 `assets.py`의 Spec에 정의되어 있습니다.

## 유지보수

1. 업데이트 전 스튜디오를 종료하고 `state/`와 실제 에셋 폴더를 함께 백업합니다. 설정 파일에 절대 경로가 있습니다. `.runtime/`에는 모델, 설치 도구, 라이브러리와 로그가 있습니다. Git에는 이 폴더들과 생성 파일을 포함하지 않습니다.
2. 재설치할 때는 Git, curl.exe, 지원되는 NVIDIA 드라이버가 있는 Windows x64 환경에서 PowerShell로 `.\setup.ps1`을 실행합니다. 공식 uv 0.14.0과 SDXL의 해시 및 ComfyUI 커밋을 확인합니다. 기존 설치가 다른 버전이면 별도 폴더에서 검증하세요. 새 환경에서 저장 폴더는 GameAssets로 시작하므로 설정에서 변경합니다.
3. Ollama는 별도로 관리합니다. 이 PC에는 이미 설치되어 있습니다. 다른 PC에서는 [Ollama](https://ollama.com/download/windows)를 설치하고 `ollama pull gemma4:e4b`로 로컬 모델을 준비합니다. 실행 시 태그를 확인하며 모델이 없다고 자동 다운로드하지 않습니다.
4. 스튜디오 실행 후 `.runtime\venv\Scripts\python.exe verify.py`로 엔진 연결과 기존 결과 파일의 정합성을 검사합니다. 설치 확인은 `.runtime\tools\uv.exe pip check --python .runtime\venv\Scripts\python.exe`를 사용합니다.
5. 스튜디오가 열리지 않으면 8765 포트와 `.runtime/studio.log`, 이미지 실패 시 8188 포트와 `.runtime/comfy.log`를 봅니다. Gemma가 연결되지 않으면 Ollama 앱을 열고 모델 태그를 확인하세요. VRAM이 부족하면 다른 게임과 GPU 앱을 닫고 수동 ComfyUI 작업과 동시에 실행하지 마세요. 생성 후 GPU 메모리를 해제하므로 다음 작업에서 다시 로드할 수 있습니다.
6. 모델 경로는 `.runtime/ComfyUI/models/checkpoints/sd_xl_base_1.0.safetensors`입니다. [공식 파일](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/sd_xl_base_1.0.safetensors)의 SHA-256은 `31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b`입니다. 깨진 파일은 별도 위치에 보관한 후 설치 스크립트로 복구하세요. 프로그램을 다른 경로로 이동하면 가상환경과 바탕 화면 바로가기도 새 경로 기준으로 다시 준비하세요.

## 3D 아바타와 리깅

[3D 아바타 작업실](http://127.0.0.1:8765/avatar)을 직접 열거나 대시보드 상단의 **VRM 편집기**를 클릭합니다. VRM 1.0을 지원하는 도구에서 쓸 수 있는 오리지널 캐릭터 Lumi를 사용합니다. 별도 AI 모델과 외부 요청 없이 로컬 Python으로 메시와 뼈대를 만들고 WebGL로 표시합니다.

![Lumi VRM에서 렌더링한 기본 자세와 손 인사, 눈 감기](docs/Lumi.png)

1. 내보내기 전에 이름과 제작자 표시명을 입력합니다. 샘플 제작자는 Local Artist입니다. 귀 모양, 머리·눈동자·피부·코트·목도리 색을 조절하세요. **설정 불러오기**로 저장된 아바타 JSON을 다시 편집할 수 있습니다.
2. **뼈대 보기**, **전신**, **얼굴**을 눌러 확인합니다. 드래그로 회전하고 휠로 확대합니다. **수동**은 캐릭터 기준 좌우 팔, 팔꿈치, 무릎을 따로 조절합니다. 고개 회전과 기울기도 지원합니다. 손 흔들기와 제자리 걷기는 관절 테스트입니다.
3. 눈 깜빡임, 좌우 윙크, 미소, 놀람, 편안함, 다섯 모음의 입 모양을 확인하세요. **말하기 테스트**는 모음 순환 시연입니다. 마이크·카메라를 사용하지 않습니다.
4. **VRM + 설정 저장**을 누르면 현재 저장 폴더의 avatar 아래에 .vrm 모델과 같은 이름의 .json 설정이 함께 생깁니다. 별도 폴더에서 관리하며 이미지·음악 보관함에는 표시되지 않습니다. VRM은 기본 T 자세, 21개 휴머노이드 뼈대와 11개 표정을 담습니다. 미리보기 자세·애니메이션은 저장하지 않습니다.
5. 샘플 VRM은 지정 폴더의 avatar/avatar_f385f666245d456e.vrm 입니다. 기본 메타데이터는 제작자 본인 사용, 개인 수익 허용, 수정 허용, 재배포 불허입니다. 법인 사용 등은 저장 전에 **상업 이용 설정**에서 선택할 수 있습니다. 파일을 제3자에게 제공하거나 게임에 포함하기 전 [VRM 메타데이터](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/meta.md)와 사용 조건을 확인하세요.

**범위** — 기본형의 각 파트에 뼈대를 배정한 간단한 리깅입니다. 큰 각도에서 옷과 팔다리가 겹칠 수 있고 손가락, 머리카락 물리, 시선 추적은 없습니다. 임의의 일러스트·3D 파일 자동 리깅, 실제 웹캠 얼굴 추적, 음성 동기화와 OBS 송출은 포함되지 않습니다. 세부 메시와 가중치 편집은 [Blender용 VRM 추가 기능](https://vrm-addon-for-blender.info/en-us/)을 지원하는 별도 환경에서 진행할 수 있습니다.

**구현** — avatar.py가 템플릿과 VRM 파일을 생성합니다. POST /api/avatar/export 에 JSON으로 name, author, ears(cat/human), usage(personalNonProfit/personalProfit/corporation), hair, iris, skin, coat, scarf 색상(#RRGGBB)을 전달합니다. 생략한 필드는 기본값을 씁니다. web/three-vrm.js는 three 0.188.0과 @pixiv/three-vrm 3.7.0을 묶은 로컬 파일입니다. MIT 고지는 web/third-party.txt에 있습니다. VRM 테스트는 glTF 구조 검사와 three-vrm 로더에서 뼈대 및 표정 동작을 확인하는 방식으로 진행했습니다.
