import json
import plistlib
from dataclasses import dataclass
from pathlib import Path

from .. import sh
from ..project import Project


@dataclass
class IosApp:
    app: Path
    bundle_id: str
    min_os: str


def build(project: Project, derived_data: Path, log: Path, scheme: str | None = None) -> IosApp:
    if project.kind == "flutter":
        sh.run(["flutter", "build", "ios", "--simulator", "--debug"], cwd=project.path, log=log)
        app = project.path / "build/ios/iphonesimulator/Runner.app"
    else:
        container = _container(project.ios_dir)
        flag = "-workspace" if container.suffix == ".xcworkspace" else "-project"
        scheme = scheme or _default_scheme(flag, container)
        sh.run(
            [
                "xcodebuild", flag, container, "-scheme", scheme,
                "-configuration", "Debug", "-sdk", "iphonesimulator",
                "-destination", "generic/platform=iOS Simulator",
                "-derivedDataPath", derived_data,
                "CODE_SIGNING_ALLOWED=NO", "build",
            ],
            cwd=project.ios_dir,
            log=log,
        )
        products = derived_data / "Build/Products/Debug-iphonesimulator"
        apps = sorted(products.glob("*.app"), key=lambda p: p.stat().st_mtime, reverse=True)
        app = apps[0] if apps else None

    if not app or not app.exists():
        raise sh.CommandError("빌드는 성공했지만 시뮬레이터용 .app을 찾지 못했습니다.")
    with (app / "Info.plist").open("rb") as f:
        info = plistlib.load(f)
    return IosApp(app, info["CFBundleIdentifier"], info.get("MinimumOSVersion", "0"))


def _container(ios_dir: Path) -> Path:
    # CocoaPods 등을 쓰면 workspace로 빌드해야 하므로 우선한다.
    found = list(ios_dir.glob("*.xcworkspace")) or list(ios_dir.glob("*.xcodeproj"))
    if (ios_dir / "Podfile").exists() and not (ios_dir / "Pods").exists():
        raise sh.CommandError(f"Pods가 설치되지 않았습니다. 먼저 `cd {ios_dir} && pod install`을 실행하세요.")
    return found[0]


def _default_scheme(flag: str, container: Path) -> str:
    info = json.loads(sh.run(["xcodebuild", "-list", "-json", flag, container]))
    schemes = (info.get("workspace") or info.get("project") or {}).get("schemes", [])
    if container.stem in schemes:
        return container.stem
    candidates = [s for s in schemes if not s.startswith("Pods")]
    if not candidates:
        raise sh.CommandError(f"빌드할 scheme을 찾지 못했습니다. --scheme으로 지정하세요. (목록: {schemes})")
    return candidates[0]
