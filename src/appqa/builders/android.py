import re
from dataclasses import dataclass
from pathlib import Path

from .. import env, sh
from ..project import Project


@dataclass
class AndroidApp:
    apk: Path
    package: str
    min_sdk: int


def build(project: Project, log: Path) -> AndroidApp:
    if project.kind == "flutter":
        sh.run(["flutter", "build", "apk", "--debug"], cwd=project.path, env=env.build_env(), log=log)
        apk = project.path / "build/app/outputs/flutter-apk/app-debug.apk"
    else:
        gradlew = project.android_dir / "gradlew"
        if not gradlew.exists():
            raise sh.CommandError(f"gradlew가 없습니다: {gradlew}")
        sh.run([gradlew, "assembleDebug"], cwd=project.android_dir, env=env.build_env(), log=log)
        apk = _find_apk(project.android_dir)

    if not apk or not apk.exists():
        raise sh.CommandError("빌드는 성공했지만 debug APK를 찾지 못했습니다.")
    return AndroidApp(apk, *_badging(apk))


def _find_apk(root: Path) -> Path | None:
    apks = [p for p in root.glob("**/build/outputs/apk/**/*debug*.apk") if "androidTest" not in p.parts]
    # 여러 모듈이 있으면 app 모듈을 우선하고, 그다음 가장 최근 빌드를 고른다.
    apks.sort(key=lambda p: ("app" in p.relative_to(root).parts[:1], p.stat().st_mtime), reverse=True)
    return apks[0] if apks else None


def _badging(apk: Path) -> tuple[str, int]:
    """APK의 패키지명과 minSdk."""
    out = sh.run([env.aapt2(), "dump", "badging", apk])
    package = re.search(r"package: name='([^']+)'", out)
    min_sdk = re.search(r"(?:minSdkVersion|sdkVersion):'(\d+)'", out)
    if not package or not min_sdk:
        raise sh.CommandError(f"APK 정보를 읽지 못했습니다: {apk}")
    return package.group(1), int(min_sdk.group(1))
