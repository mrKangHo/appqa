# appqa

앱 **프로젝트 경로**와 **기획서**를 기준으로 Android·iOS 앱을 자동으로 QA하고, 문제를 개발자에게 보고하는 도구입니다.
CLI와 로컬 웹 대시보드(GUI)를 함께 제공합니다.

> **현재 상태: 1단계 (기반)**
> 지금은 프로젝트 빌드 → 지정한 최소 OS의 에뮬레이터·시뮬레이터에 설치 → 실행 → 크래시 확인과 결과 수집까지 동작합니다.
> AI 에이전트 선택과 기획서 등록은 설정까지만 되며, 이를 사용하는 탐색 테스트·기획서 기준 테스트·버그 보고는 다음 단계에서 구현합니다.
> 전체 계획은 [docs/ROADMAP.md](docs/ROADMAP.md)를 보세요.

## 목차
- [주요 기능](#주요-기능)
- [요구 사항](#요구-사항)
- [설치](#설치)
- [빠른 시작](#빠른-시작)
- [GUI 사용법](#gui-사용법)
- [CLI 사용법](#cli-사용법)
- [프로젝트 설정 파일](#프로젝트-설정-파일)
- [테스트 기기 선택 규칙](#테스트-기기-선택-규칙)
- [실행 결과](#실행-결과)
- [문제 해결](#문제-해결)
- [폴더 구조](#폴더-구조)

## 주요 기능
- **프로젝트 경로로 테스트**: APK·IPA 파일 대신 소스 프로젝트 폴더를 지정하면 종류를 자동으로 인식해 빌드합니다.
  - Android (Gradle), iOS (Xcode `.xcodeproj` / `.xcworkspace`), Flutter, React Native
- **최소 OS 기준 테스트**: 프로젝트별로 최소 Android API 레벨과 iOS 버전을 정하면, 그에 맞는 에뮬레이터·시뮬레이터를 고르거나 만들어 테스트합니다.
- **AI 에이전트 선택**: 이 맥에 설치된 AI 코딩 에이전트(Claude Code, Codex CLI, Gemini CLI, OpenCode 등)를 감지해 고를 수 있습니다. 기본값은 Claude Code입니다.
- **기획서 등록**: PDF, PPT/PPTX, Keynote, 화면 이미지 파일과 Figma 링크를 테스트 기준으로 등록합니다.
- **결과 수집**: 실행 화면 스크린샷, 빌드 로그, logcat, 크래시 로그를 실행마다 저장하고 대시보드에서 이력으로 봅니다.

## 요구 사항
| 항목 | 용도 | 비고 |
|---|---|---|
| macOS | 전체 | iOS 시뮬레이터는 macOS에서만 동작합니다. |
| [uv](https://docs.astral.sh/uv/) | Python 실행·의존성 관리 | `brew install uv` |
| Python 3.11 이상 | 실행 | uv가 자동으로 준비합니다. |
| Android Studio | Android 테스트 | Android SDK, 에뮬레이터, JDK(내장 JBR)를 사용합니다. |
| Xcode | iOS 테스트 | iOS 시뮬레이터 런타임이 하나 이상 필요합니다. |
| Flutter SDK | Flutter 프로젝트 | Flutter 프로젝트를 테스트할 때만 필요합니다. |
| CocoaPods | Pod을 쓰는 iOS 프로젝트 | 테스트 전에 `pod install`이 되어 있어야 합니다. |
| AI 에이전트 CLI | 다음 단계 기능 | 예: [Claude Code](https://claude.com/claude-code) |

도구는 다음 경로를 자동으로 찾으므로 `PATH`나 환경 변수를 따로 설정하지 않아도 됩니다.
- Android SDK: `ANDROID_HOME` → `ANDROID_SDK_ROOT` → `~/Library/Android/sdk`
- JDK: `JAVA_HOME` → Android Studio 내장 JDK

## 설치
```bash
git clone https://github.com/mrKangHo/appqa.git
cd appqa
uv sync
```

설치가 끝나면 `uv run appqa --help`로 명령 목록을 확인할 수 있습니다.

> CLI 명령은 **이 저장소 폴더에서 실행**하세요. 프로젝트 설정(`projects/`)과 실행 결과(`runs/`)가 현재 폴더 기준으로 저장됩니다.
> `appqa gui`는 어디서 실행해도 저장소 폴더를 기준으로 동작합니다.

## 빠른 시작

### GUI로 시작하기
```bash
uv run appqa gui
```
1. 브라우저에 대시보드(http://127.0.0.1:8765)가 열립니다.
2. **+ 프로젝트 추가** → **선택…**으로 앱 프로젝트 폴더를 고르고 **등록**합니다.
3. 필요하면 **테스트 환경**에서 최소 OS를 정하고 **설정 저장**을 누릅니다.
4. **테스트 실행**에서 **실행**을 누르고, 아래 **테스트 결과**에서 결과를 확인합니다.

### CLI로 시작하기
```bash
uv run appqa init ~/work/my-app --ios-min-os 16.0 --android-min-os 26   # 프로젝트 등록
uv run appqa run my-app                                                   # 빌드 → 설치 → 실행 → 결과 수집
open runs/                                                                # 결과 폴더 열기
```

---

## GUI 사용법

### 실행과 종료
```bash
uv run appqa gui                 # 서버를 켜고 브라우저를 엽니다
uv run appqa gui --port 9000     # 다른 포트 사용
uv run appqa gui --no-open       # 브라우저를 자동으로 열지 않음
```
- 주소: `http://127.0.0.1:8765` (기본 포트)
- 종료: 터미널에서 `Ctrl+C`
- 대시보드는 **이 맥에서만** 접속할 수 있습니다(`127.0.0.1`에만 열림).
- 설정은 CLI와 같은 파일(`projects/<이름>.toml`)을 쓰므로, GUI에서 바꾼 설정이 CLI에도 그대로 적용됩니다.

### 화면 구성
```
┌──────────────┬──────────────────────────────────────────────┐
│ appqa        │ 프로젝트 이름 / 경로 / 종류          [등록 해제] │
│ [+ 프로젝트]  ├──────────────────────────────────────────────┤
│              │ 테스트 기준 기획서                              │
│ 프로젝트 목록  ├───────────────────────┬──────────────────────┤
│  - my-app    │ 테스트 환경             │ 테스트 실행            │
│  - shop-ios  │  AI 에이전트 / Android  │  [전체|Android|iOS]   │
│              │  iOS / 실행             │  [실행] + 진행 로그    │
│              ├───────────────────────┴──────────────────────┤
│              │ 테스트 결과 (실행 이력)                          │
└──────────────┴──────────────────────────────────────────────┘
```

### 1. 프로젝트 추가·해제
- **+ 프로젝트 추가**를 누르고 다음을 입력합니다.
  - **프로젝트 폴더**: **선택…**을 누르면 macOS 폴더 선택 창이 열립니다. 경로를 직접 붙여 넣어도 됩니다.
  - **이름 (선택)**: 비우면 폴더 이름을 씁니다. `ios`, `android`처럼 하위 폴더를 고를 때는 `mapPhoto`처럼 알아보기 쉬운 이름을 넣는 것이 좋습니다.
- 등록할 때 프로젝트 소스에서 최소 OS 값을 읽어 기본값으로 채웁니다(`minSdk`, `IPHONEOS_DEPLOYMENT_TARGET`).
- 왼쪽 목록에는 프로젝트 종류, 테스트 가능한 플랫폼, 등록된 기획서 개수가 표시됩니다.
- **등록 해제**는 설정 파일만 지웁니다. 앱 프로젝트와 테스트 결과(`runs/`)는 남습니다.

### 2. 테스트 기준 기획서
테스트의 기준이 될 기획서를 등록합니다. 기획서가 없으면 앱 실행·크래시 여부만 확인합니다.

**파일 추가**
- 점선 영역에 파일을 끌어다 놓거나, 클릭해서 선택합니다. 여러 개를 한 번에 올릴 수 있습니다.
- 지원 형식: `.pdf`, `.ppt`, `.pptx`, `.key`, `.png`, `.jpg`, `.jpeg`
- 올린 파일은 `projects/<이름>/specs/`에 **복사**됩니다. 원본을 옮기거나 지워도 괜찮습니다.
- 같은 이름의 파일을 다시 올리면 `기획서 (2).pdf`처럼 번호를 붙여 따로 보관합니다.

**Figma 추가**
1. Figma 개인 액세스 토큰을 처음 한 번 입력하고 **저장**합니다.
   - Figma → Settings → Security → Personal access tokens에서 발급합니다.
   - 토큰은 이 맥의 `.appqa/settings.json`(권한 600)에만 저장되고 git에는 올라가지 않습니다.
   - 환경 변수 `FIGMA_TOKEN`을 설정해도 됩니다.
2. Figma 파일 링크(`https://www.figma.com/design/...`)를 붙여 넣고 **Figma 추가**를 누릅니다.
   - 토큰이 있으면 링크에 접근할 수 있는지 확인하고 실제 파일 이름을 가져옵니다.
   - 특정 프레임 링크(`?node-id=...`)도 그대로 저장됩니다.

**목록**
- 제목을 누르면 파일은 브라우저에서 열리고, Figma는 Figma로 이동합니다.
- **삭제**하면 목록에서 빠지고, 복사해 둔 파일도 지워집니다.

### 3. 테스트 환경
입력값 아래에 안내 문구가 바로 표시됩니다. 예: 지정한 버전의 기기가 없으면 어떤 버전으로 대신 테스트하는지 알려 줍니다.

| 항목 | 설명 |
|---|---|
| **AI 에이전트** | 이 맥에 설치된 에이전트 목록입니다. 기본값은 **Claude Code**이고, 고르면 버전과 설치 경로가 표시됩니다. **↻**를 누르면 새로 설치한 에이전트를 다시 찾습니다. |
| **Android · 최소 API 레벨** | 테스트할 Android API 레벨입니다(예: 26 = Android 8.0). 비우면 빌드된 APK의 `minSdk`를 씁니다. |
| **Android · 에뮬레이터** | **자동**이면 최소 API 레벨에 맞춰 고릅니다. 특정 AVD를 고르면 최소 API 설정보다 우선합니다. |
| **iOS · 최소 iOS 버전** | 테스트할 iOS 버전입니다(예: 16.0). 설치된 런타임 목록에서 고를 수 있습니다. 비우면 빌드된 앱의 `MinimumOSVersion`을 씁니다. |
| **iOS · 시뮬레이터** | **자동**이면 최소 iOS 버전에 맞춰 고릅니다. 특정 시뮬레이터를 고르면 최소 버전 설정보다 우선합니다. |
| **iOS · Scheme** | Xcode 빌드 scheme입니다. 비우면 프로젝트 이름과 같은 scheme, 없으면 Pods가 아닌 첫 scheme을 씁니다. |
| **실행 · 크래시 확인 대기** | 앱을 실행한 뒤 살아 있는지 확인하기까지 기다리는 시간(초)입니다. 기본 5초. |

설정을 바꾼 뒤 **설정 저장**을 누르세요. **실행**을 누를 때도 자동으로 저장됩니다.
프로젝트에 없는 플랫폼(예: iOS 전용 프로젝트의 Android)은 표시되지 않습니다.

### 4. 테스트 실행
1. 대상 플랫폼을 고릅니다: **전체**, **Android**, **iOS**
2. **실행**을 누르면 다음 순서로 진행되고, 진행 로그가 실시간으로 표시됩니다.
   1. 빌드 (Gradle / xcodebuild / flutter)
   2. 최소 OS에 맞는 에뮬레이터·시뮬레이터 준비(필요하면 부팅하거나 생성)
   3. 앱 설치와 실행
   4. 대기 시간이 지난 뒤 앱이 살아 있는지 확인하고, 스크린샷과 로그 수집
- 테스트는 **한 번에 하나만** 실행됩니다(기기를 같이 쓰기 때문). 다른 프로젝트가 실행 중이면 **실행** 버튼이 비활성화됩니다.
- 첫 빌드는 Gradle, NDK, CocoaPods 등을 내려받느라 오래 걸릴 수 있습니다.

### 5. 테스트 결과
실행할 때마다 카드가 하나씩 쌓이고, 카드 안에 플랫폼별 결과가 표시됩니다.

| 표시 | 의미 |
|---|---|
| **통과** | 앱이 실행되었고, 대기 시간 뒤에도 살아 있음 |
| **크래시** | 실행 직후 앱 프로세스가 종료됨 |
| **빌드 실패** | 빌드 단계에서 실패함 (빌드 로그 확인) |
| **오류** | 기기 준비·설치 등 다른 단계에서 실패함 |

- **스크린샷**: 실행 화면입니다. 클릭하면 크게 보입니다.
- **OS 정보**: 실제로 테스트한 OS와 목표 OS. 예: `iOS 26.5 (목표 iOS 15.0)`
- **노란 경고**: 목표 버전의 기기가 없어 다른 버전으로 대신 테스트한 경우, 정확한 버전을 설치하는 명령을 알려 줍니다.
- **링크**: 빌드 로그, logcat(Android), 크래시 로그

---

## CLI 사용법

모든 명령은 저장소 폴더에서 `uv run appqa <명령>` 형태로 실행합니다. 각 명령의 도움말은 `uv run appqa <명령> --help`로 볼 수 있습니다.

| 명령 | 설명 |
|---|---|
| `detect` | 프로젝트 종류와 테스트 가능한 플랫폼 확인 |
| `init` | 프로젝트 등록, 설정 파일 생성 |
| `projects` | 등록된 프로젝트 목록 |
| `agents` | 설치된 AI 에이전트 목록 |
| `run` | 빌드 → 설치 → 실행 → 결과 수집 |
| `gui` | 웹 대시보드 실행 |

### `appqa detect <경로>`
프로젝트를 등록하기 전에 제대로 인식되는지 확인합니다.
```bash
$ uv run appqa detect ~/work/my-app
경로:     /Users/me/work/my-app
종류:     flutter
Android:  /Users/me/work/my-app/android
iOS:      /Users/me/work/my-app/ios
```
- 종류: `native`, `flutter`, `react-native`
- 프로젝트 루트나 그 아래 `android/`, `ios/` 폴더에서 Gradle·Xcode 프로젝트를 찾습니다.

### `appqa init <경로> [옵션]`
프로젝트를 등록하고 `projects/<이름>.toml`을 만듭니다.

| 옵션 | 설명 | 기본값 |
|---|---|---|
| `--name` | 프로젝트 이름 | 폴더 이름 |
| `--android-min-os` | 테스트할 최소 Android API 레벨 | 소스의 `minSdk` |
| `--ios-min-os` | 테스트할 최소 iOS 버전 (예: `15.0`) | 소스의 `IPHONEOS_DEPLOYMENT_TARGET` |
| `--agent` | AI 에이전트 id (`appqa agents`로 확인) | `claude` |
| `--force` | 같은 이름의 설정이 있으면 덮어쓰기 | 끔 |

```bash
uv run appqa init ~/work/mapPhoto/ios --name mapPhoto --ios-min-os 16.0
uv run appqa init ~/work/shop --android-min-os 26 --agent codex
```
- 소스에서 최소 OS를 읽지 못하면(예: Flutter의 `flutter.minSdkVersion`) 비워 두고, 실행할 때 빌드 결과에서 읽습니다.
- 기획서는 GUI에서 추가하거나 설정 파일에 직접 적습니다([설정 파일](#프로젝트-설정-파일) 참고).

### `appqa projects`
```bash
$ uv run appqa projects
mapPhoto             Claude Code    Android 앱 기본값      iOS iOS 16.0   /Users/me/work/mapPhoto/ios
shop                 Codex CLI      Android API 26     iOS 앱 기본값      /Users/me/work/shop
```

### `appqa agents`
이 맥에 설치된 AI 에이전트를 보여 줍니다.
```bash
$ uv run appqa agents
claude     Claude Code (기본)         2.1.311 (Claude Code)       /opt/homebrew/bin/claude
codex      Codex CLI                codex-cli 0.172.0           /opt/homebrew/bin/codex
opencode   OpenCode                 opencode v2.4.3             /opt/homebrew/bin/opencode
```
감지 대상: Claude Code(`claude`), Codex CLI(`codex`), Gemini CLI(`gemini`), OpenCode(`opencode`), Cursor Agent(`cursor`), GitHub Copilot CLI(`copilot`), Qwen Code(`qwen`), Aider(`aider`), Goose(`goose`), Amp(`amp`), Factory Droid(`droid`), Hermes Agent(`hermes`)

`PATH` 외에 `~/.local/bin`, `~/.claude/local`, `~/.npm-global/bin`, `~/.bun/bin`, `~/.cargo/bin`, `/opt/homebrew/bin`, `/usr/local/bin`도 찾아봅니다.

### `appqa run <이름 또는 경로> [옵션]`
프로젝트를 빌드해 설정된 최소 OS 기기에 설치·실행하고 결과를 수집합니다.

| 옵션 | 설명 | 기본값 |
|---|---|---|
| `--platform` | `android`, `ios`, `all` | `all` (프로젝트에 있는 플랫폼 전부) |
| `--android-min-os` | 이번 실행만 Android API 레벨 변경 | 설정 파일 값 |
| `--ios-min-os` | 이번 실행만 iOS 버전 변경 | 설정 파일 값 |
| `--agent` | 이번 실행만 AI 에이전트 변경 | 설정 파일 값 |
| `--out` | 결과 저장 폴더 | `runs` |

```bash
uv run appqa run mapPhoto                          # 등록된 이름으로 실행
uv run appqa run mapPhoto --platform ios           # iOS만
uv run appqa run mapPhoto --ios-min-os 17.0        # 이번만 iOS 17로
uv run appqa run ~/work/other-app                  # 등록하지 않은 경로도 실행 가능 (앱의 최소 OS 사용)
```

출력 예시:
```
[ios] 빌드 중 (xcodebuild)...
[ios] 시뮬레이터 준비 중 (iOS 15.0)...
[ios] 설치 및 실행: com.example.sampleApp
[ios] 주의: iOS 15.0 런타임이 없어 iOS 26.5에서 테스트했습니다. 정확한 버전으로 테스트하려면: xcodebuild -downloadPlatform iOS -buildVersion 15.0
[ios] pass

결과: runs/20261204-105455-sample_app
  ios      pass          com.example.sampleApp          iOS 26.5 (목표 iOS 15.0)
```
- 하나라도 `pass`가 아니면 종료 코드 `1`을 돌려주므로 CI나 스크립트에서 쓸 수 있습니다.

### `appqa gui [옵션]`
| 옵션 | 설명 | 기본값 |
|---|---|---|
| `--port` | 포트 | `8765` |
| `--open / --no-open` | 브라우저 자동 열기 | `--open` |

---

## 프로젝트 설정 파일
`appqa init`이나 GUI로 등록하면 `projects/<이름>.toml`이 만들어집니다. 직접 수정해도 됩니다.
`#`으로 시작하는 줄은 비활성 항목입니다. `#`을 지우고 값을 넣으면 적용됩니다.

```toml
# appqa 프로젝트 테스트 환경 설정
name = "mapPhoto"
path = "/Users/me/work/mapPhoto/ios"

[run]
wait = 5.0                      # 실행 후 크래시 확인까지 대기(초)

[agent]
name = "claude"                 # AI 에이전트: claude | codex | gemini | opencode | ...

[android]
min_os = 26                     # 테스트할 최소 Android API 레벨 (비우면 앱의 minSdk)
# avd = "Pixel_8_API_34"        # 특정 AVD 강제 지정 (min_os보다 우선)

[ios]
min_os = "16.0"                 # 테스트할 최소 iOS 버전 (비우면 앱의 MinimumOSVersion)
# simulator = "iPhone 17"       # 특정 시뮬레이터 이름/UDID 강제 지정 (min_os보다 우선)
# scheme = "Runner"             # Xcode 빌드 scheme

# 테스트 기준 기획서
[[specs]]
type = "file"
title = "홈화면 기획서_v1.pdf"
path = "홈화면 기획서_v1.pdf"     # projects/<이름>/specs/ 기준 경로
added_at = "2026-12-04 11:16"

[[specs]]
type = "figma"
title = "Sample App Spec"
url = "https://www.figma.com/design/AbC123xyz/Sample-App-Spec?node-id=1-2"
added_at = "2026-12-04 11:16"
```

| 키 | 설명 |
|---|---|
| `path` | 앱 프로젝트 경로 (절대 경로) |
| `run.wait` | 실행 후 크래시 확인까지 대기 시간(초) |
| `agent.name` | AI 에이전트 id. 없으면 `claude` |
| `android.min_os` | 최소 API 레벨(정수). 앱의 `minSdk`보다 낮으면 설치할 수 없어 실행 전에 오류로 알려 줍니다. |
| `android.avd` | 사용할 AVD 이름 |
| `ios.min_os` | 최소 iOS 버전(문자열). 앱의 `MinimumOSVersion`보다 낮으면 오류로 알려 줍니다. |
| `ios.simulator` | 사용할 시뮬레이터 이름 또는 UDID |
| `ios.scheme` | Xcode 빌드 scheme |
| `specs` | 기획서 목록. `type`은 `file` 또는 `figma` |

`projects/` 폴더에는 로컬 경로와 기획서 원본이 들어가므로 git에서 제외되어 있습니다.

## 테스트 기기 선택 규칙

### Android
1. `avd`를 지정했으면 그 AVD를 씁니다.
2. 같은 API 레벨의 기기가 이미 켜져 있으면 그 기기를 씁니다.
3. 같은 API 레벨의 AVD가 있으면 부팅합니다.
4. 그 API 레벨의 시스템 이미지가 설치되어 있으면 `appqa_api<레벨>` AVD를 **자동으로 만듭니다**.
5. 그것도 없으면 **더 높은 API 중 가장 낮은 AVD**로 테스트하고, 정확한 버전을 설치하는 명령과 함께 경고를 남깁니다.
   ```bash
   sdkmanager "system-images;android-26;google_apis;arm64-v8a"
   ```

### iOS
1. `simulator`를 지정했으면 그 시뮬레이터를 씁니다.
2. 최소 버전과 **메이저 버전이 같은 런타임**(예: 16.0 → iOS 16.x)의 iPhone 시뮬레이터를 씁니다. 켜져 있는 기기를 먼저 고릅니다.
3. 그 런타임이 없으면 **더 높은 버전 중 가장 낮은 런타임**으로 테스트하고 경고를 남깁니다.
   ```bash
   xcodebuild -downloadPlatform iOS -buildVersion 16.0
   ```
4. 해당 런타임에 iPhone 시뮬레이터가 없거나, 목록에는 있지만 손상되어 부팅되지 않으면 `appqa <기종>` 시뮬레이터를 **자동으로 만듭니다**.

## 실행 결과
실행할 때마다 `runs/<날짜-시간>-<이름>/`에 저장됩니다.
```
runs/20261204-110611-mapPhoto/
├── summary.json          # 전체 결과
├── android/
│   ├── build.log         # 빌드 로그
│   ├── launch.png        # 실행 화면 스크린샷
│   ├── logcat.txt        # 실행 중 logcat
│   └── crash.txt         # 크래시가 났을 때 crash 버퍼 내용
└── ios/
    ├── build.log
    └── launch.png        # iOS 크래시 리포트는 ~/Library/Logs/DiagnosticReports 의 경로를 summary.json에 기록
```

`summary.json` 예시:
```json
{
  "name": "mapPhoto",
  "project": "/Users/me/work/mapPhoto/ios",
  "kind": "native",
  "finished_at": "2026-12-04 11:06:26",
  "results": [
    {
      "platform": "ios",
      "status": "pass",
      "message": "",
      "app_id": "com.example.mapPhoto",
      "device": "iPhone 17 (2BF341AD-...)",
      "os_target": "iOS 16.0",
      "os_tested": "iOS 26.5",
      "warning": "iOS 16.0 런타임이 없어 iOS 26.5에서 테스트했습니다. ...",
      "artifacts": { "build_log": "runs/.../ios/build.log", "screenshot": "runs/.../ios/launch.png" }
    }
  ]
}
```
`status` 값: `pass`, `crash`, `build_failed`, `error`

## 문제 해결
| 증상 | 해결 |
|---|---|
| `Android SDK를 찾을 수 없습니다` | Android Studio를 설치하거나 `ANDROID_HOME`을 설정하세요. |
| `JDK를 찾을 수 없습니다` | Android Studio를 설치하거나 `JAVA_HOME`을 설정하세요. |
| `사용할 Android 에뮬레이터(AVD)가 없습니다` | Android Studio → Device Manager에서 AVD를 만드세요. |
| `cmdline-tools의 avdmanager를 찾을 수 없습니다` | Android Studio → SDK Manager → SDK Tools에서 *Android SDK Command-line Tools*를 설치하세요. |
| `Pods가 설치되지 않았습니다` | 안내된 폴더에서 `pod install`을 실행하세요. |
| `빌드할 scheme을 찾지 못했습니다` | GUI의 Scheme 칸이나 설정 파일의 `ios.scheme`에 scheme을 지정하세요. |
| `설정한 min_os가 앱의 minSdk보다 낮아 설치할 수 없습니다` | 최소 OS를 앱의 최소 지원 버전 이상으로 올리세요. |
| 빌드 실패 | 결과의 **빌드 로그**(`runs/.../build.log`)에서 원인을 확인하세요. 오류 마지막 30줄은 결과 메시지에도 표시됩니다. |
| 첫 Android 빌드가 매우 느림 | Gradle·NDK·SDK Platform을 내려받는 중입니다. 두 번째부터 빨라집니다. |
| 대시보드 포트가 이미 사용 중 | `uv run appqa gui --port 9000` |

## 폴더 구조
```
.
├── src/appqa/
│   ├── cli.py              # CLI 명령 (typer)
│   ├── config.py           # 프로젝트 설정 파일 읽기·쓰기
│   ├── project.py          # 프로젝트 종류 인식
│   ├── runner.py           # 빌드 → 설치 → 실행 → 결과 수집
│   ├── agents.py           # AI 에이전트 감지
│   ├── specs.py            # 기획서 관리, Figma 연동
│   ├── env.py              # Android SDK·JDK 경로 탐색
│   ├── sh.py               # 명령 실행 헬퍼
│   ├── builders/           # android.py, ios.py: 플랫폼별 빌드
│   ├── devices/            # android.py, ios.py: 에뮬레이터·시뮬레이터 제어
│   └── web/
│       ├── server.py       # 대시보드 API (FastAPI)
│       └── static/index.html
├── docs/ROADMAP.md         # 개발 순서
├── projects/               # (git 제외) 프로젝트 설정과 기획서
├── runs/                   # (git 제외) 실행 결과
└── .appqa/                 # (git 제외) Figma 토큰 등 로컬 설정, iOS 빌드 캐시
```

## 개발 계획
[docs/ROADMAP.md](docs/ROADMAP.md) 참고.
1. ✅ 기반: 빌드·실행, 환경 설정, GUI, 에이전트 선택, 기획서 등록
2. 유닛 테스트 연동
3. 탐색 테스트 (기획서 없이 모든 화면 점검)
4. 기획서 분석 → 테스트 케이스 생성
5. 기획서 기준 테스트·판정
6. 버그 보고 (HTML 리포트, Slack, Jira, 재현 유닛 테스트 초안)
