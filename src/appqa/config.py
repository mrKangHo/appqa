"""프로젝트별 테스트 환경 설정 (projects/<이름>.toml)."""

import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .agents import DEFAULT_AGENT
from .project import Project

PROJECTS_DIR = Path("projects")


@dataclass
class AndroidConfig:
    min_os: int | None = None  # API 레벨
    avd: str | None = None


@dataclass
class IosConfig:
    min_os: str | None = None  # 예: "15.0"
    simulator: str | None = None
    scheme: str | None = None


@dataclass
class ProjectConfig:
    name: str
    path: Path
    wait: float = 5.0
    agent: str = DEFAULT_AGENT  # 기획서 분석·테스트 판정에 쓸 AI 에이전트 (agents.KNOWN_AGENTS의 id)
    android: AndroidConfig = field(default_factory=AndroidConfig)
    ios: IosConfig = field(default_factory=IosConfig)
    # 테스트 기준 기획서: {"type": "file", "title", "path"} 또는 {"type": "figma", "title", "url"}
    specs: list[dict] = field(default_factory=list)

    @property
    def file(self) -> Path:
        return PROJECTS_DIR / f"{self.name}.toml"

    @property
    def spec_dir(self) -> Path:
        return PROJECTS_DIR / self.name / "specs"

    @classmethod
    def load(cls, file: Path) -> "ProjectConfig":
        data = tomllib.loads(file.read_text())
        return cls(
            name=data["name"],
            path=Path(data["path"]),
            wait=data.get("run", {}).get("wait", 5.0),
            agent=data.get("agent", {}).get("name", DEFAULT_AGENT),
            android=AndroidConfig(**data.get("android", {})),
            ios=IosConfig(**data.get("ios", {})),
            specs=data.get("specs", []),
        )

    def save(self):
        def line(key, value, comment, example=None):
            text = f"# {key} = {_toml(example)}" if value is None else f"{key} = {_toml(value)}"
            return f"{text:<32}# {comment}"

        PROJECTS_DIR.mkdir(exist_ok=True)
        self.file.write_text("\n".join([
            "# appqa 프로젝트 테스트 환경 설정",
            f"name = {_toml(self.name)}",
            f"path = {_toml(str(self.path))}",
            "",
            "[run]",
            line("wait", self.wait, "실행 후 크래시 확인까지 대기(초)"),
            "",
            "[agent]",
            line("name", self.agent, "AI 에이전트: claude | codex | gemini | opencode | ... (appqa agents로 확인)"),
            "",
            "[android]",
            line("min_os", self.android.min_os, "테스트할 최소 Android API 레벨 (비우면 앱의 minSdk)", 24),
            line("avd", self.android.avd, "특정 AVD 강제 지정 (min_os보다 우선)", "Pixel_8_API_34"),
            "",
            "[ios]",
            line("min_os", self.ios.min_os, "테스트할 최소 iOS 버전 (비우면 앱의 MinimumOSVersion)", "15.0"),
            line("simulator", self.ios.simulator, "특정 시뮬레이터 이름/UDID 강제 지정 (min_os보다 우선)", "iPhone 17"),
            line("scheme", self.ios.scheme, "Xcode 빌드 scheme", "Runner"),
            "",
            "# 테스트 기준 기획서 (appqa gui 또는 직접 추가)",
            *(
                "\n".join(["[[specs]]", *(f"{k} = {_toml(v)}" for k, v in spec.items()), ""])
                for spec in self.specs
            ),
        ]))


def _toml(v) -> str:
    # JSON 문자열 이스케이프는 TOML 기본 문자열과 호환된다.
    return json.dumps(v, ensure_ascii=False) if isinstance(v, str) else str(v)


def find(target: str) -> ProjectConfig | None:
    """이름 또는 프로젝트 경로로 저장된 설정을 찾는다."""
    if (PROJECTS_DIR / f"{target}.toml").exists():
        return ProjectConfig.load(PROJECTS_DIR / f"{target}.toml")
    path = Path(target).expanduser().resolve()
    for file in PROJECTS_DIR.glob("*.toml"):
        config = ProjectConfig.load(file)
        if config.path == path:
            return config
    return None


def from_project(project: Project, name: str | None = None) -> ProjectConfig:
    """프로젝트 소스에서 읽을 수 있는 최소 OS 값으로 초기 설정을 만든다."""
    config = ProjectConfig(name or project.path.name, project.path)
    if project.android_dir:
        config.android.min_os = _android_min_sdk(project.android_dir)
    if project.ios_dir:
        config.ios.min_os = _ios_deployment_target(project.ios_dir)
    return config


def _android_min_sdk(android_dir: Path) -> int | None:
    for gradle in [*android_dir.glob("app/build.gradle*"), *android_dir.glob("*/build.gradle*")]:
        m = re.search(r"minSdk(?:Version)?\s*(?:=\s*)?(\d+)", gradle.read_text())
        if m:
            return int(m.group(1))
    return None  # 예: Flutter의 flutter.minSdkVersion처럼 소스에서 숫자를 알 수 없는 경우


def _ios_deployment_target(ios_dir: Path) -> str | None:
    for pbxproj in ios_dir.glob("*.xcodeproj/project.pbxproj"):
        versions = re.findall(r"IPHONEOS_DEPLOYMENT_TARGET = ([\d.]+);", pbxproj.read_text())
        if versions:
            return min(versions, key=_version)
    return None


def _version(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))
