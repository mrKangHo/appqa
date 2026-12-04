import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Project:
    path: Path
    kind: str  # "flutter" | "react-native" | "native"
    android_dir: Path | None
    ios_dir: Path | None

    @property
    def platforms(self) -> list[str]:
        return [p for p, d in (("android", self.android_dir), ("ios", self.ios_dir)) if d]


def _is_gradle(d: Path) -> bool:
    return any((d / f).exists() for f in ("settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts"))


def _is_xcode(d: Path) -> bool:
    return any(d.glob("*.xcworkspace")) or any(d.glob("*.xcodeproj"))


def _find(path: Path, check, sub: str) -> Path | None:
    for d in (path, path / sub):
        if d.is_dir() and check(d):
            return d
    return None


def detect(path: Path) -> Project:
    path = path.expanduser().resolve()
    if not path.is_dir():
        raise ValueError(f"프로젝트 경로가 아닙니다: {path}")

    kind = "native"
    if (path / "pubspec.yaml").exists():
        kind = "flutter"
    elif (path / "package.json").exists():
        deps = json.loads((path / "package.json").read_text())
        if "react-native" in {**deps.get("dependencies", {}), **deps.get("devDependencies", {})}:
            kind = "react-native"

    project = Project(path, kind, _find(path, _is_gradle, "android"), _find(path, _is_xcode, "ios"))
    if not project.platforms:
        raise ValueError(f"Android(Gradle) 또는 iOS(Xcode) 프로젝트를 찾지 못했습니다: {path}")
    return project
