"""프로젝트 경로 → 빌드 → 설치 → 실행 → 결과 수집 (스모크 테스트)."""

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import sh
from .config import ProjectConfig, _version
from .builders import android as android_builder
from .builders import ios as ios_builder
from .devices.android import AndroidDevice
from .devices.ios import IosSimulator
from .env import EnvError
from .project import Project

WORK_DIR = Path(".appqa")


@dataclass
class PlatformResult:
    platform: str
    status: str = "pending"  # pass | crash | build_failed | error
    message: str = ""
    app_id: str = ""
    device: str = ""
    os_target: str = ""  # 테스트하려던 최소 OS
    os_tested: str = ""  # 실제로 테스트한 OS
    warning: str = ""
    artifacts: dict = field(default_factory=dict)


def run(project: Project, platforms: list[str], out_dir: Path, config: ProjectConfig, on_step=print) -> list[PlatformResult]:
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for platform in platforms:
        result = PlatformResult(platform)
        pdir = out_dir / platform
        pdir.mkdir(exist_ok=True)
        step = lambda msg: on_step(f"[{platform}] {msg}")
        try:
            (_run_android if platform == "android" else _run_ios)(project, pdir, config, result, step)
        except (sh.CommandError, EnvError) as e:
            if result.status == "pending":
                result.status = "error"
            result.message = str(e)
        if result.warning:
            step(f"주의: {result.warning}")
        step(f"{result.status} {result.message.splitlines()[0] if result.message else ''}")
        results.append(result)

    (out_dir / "summary.json").write_text(
        json.dumps(
            {
                "name": config.name,
                "project": str(project.path),
                "kind": project.kind,
                "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "results": [asdict(r) for r in results],
            },
            ensure_ascii=False, indent=2,
        )
    )
    return results


def _run_android(project: Project, pdir: Path, config: ProjectConfig, result: PlatformResult, step):
    step("빌드 중 (gradle)...")
    result.artifacts["build_log"] = str(pdir / "build.log")
    result.status = "build_failed"
    app = android_builder.build(project, pdir / "build.log")
    result.status = "pending"
    result.app_id = app.package

    api = config.android.min_os or app.min_sdk
    if api < app.min_sdk:
        raise sh.CommandError(f"설정한 min_os(API {api})가 앱의 minSdk(API {app.min_sdk})보다 낮아 설치할 수 없습니다.")
    result.os_target = f"API {api}"

    step(f"에뮬레이터 준비 중 (API {api})...")
    device, result.warning = AndroidDevice.ensure(config.android.avd, api)
    result.device = device.serial
    result.os_tested = f"API {device.api_level()}"

    step(f"설치 및 실행: {app.package}")
    device.install(app.apk)
    device.launch(app.package)
    time.sleep(config.wait)

    device.screenshot(pdir / "launch.png")
    device.save_logs(pdir / "logcat.txt")
    result.artifacts.update(screenshot=str(pdir / "launch.png"), logcat=str(pdir / "logcat.txt"))

    if device.is_running(app.package):
        result.status = "pass"
    else:
        result.status = "crash"
        crash = device.crash_log()
        (pdir / "crash.txt").write_text(crash)
        result.artifacts["crash"] = str(pdir / "crash.txt")
        result.message = "앱 실행 직후 프로세스가 종료되었습니다.\n" + crash[-2000:]


def _run_ios(project: Project, pdir: Path, config: ProjectConfig, result: PlatformResult, step):
    step("빌드 중 (xcodebuild)...")
    result.artifacts["build_log"] = str(pdir / "build.log")
    result.status = "build_failed"
    derived = WORK_DIR / "DerivedData" / project.path.name
    app = ios_builder.build(project, derived, pdir / "build.log", config.ios.scheme)
    result.status = "pending"
    result.app_id = app.bundle_id

    min_os = config.ios.min_os or app.min_os
    if _version(min_os) < _version(app.min_os):
        raise sh.CommandError(f"설정한 min_os(iOS {min_os})가 앱의 MinimumOSVersion(iOS {app.min_os})보다 낮아 설치할 수 없습니다.")
    result.os_target = f"iOS {min_os}"

    step(f"시뮬레이터 준비 중 (iOS {min_os})...")
    sim, result.warning = IosSimulator.ensure(config.ios.simulator, min_os)
    result.device = f"{sim.name} ({sim.udid})"
    result.os_tested = f"iOS {sim.os_version()}"

    step(f"설치 및 실행: {app.bundle_id}")
    sim.install(app.app)
    started = time.time()
    pid = sim.launch(app.bundle_id)
    time.sleep(config.wait)

    sim.screenshot(pdir / "launch.png")
    result.artifacts["screenshot"] = str(pdir / "launch.png")

    if sim.is_running(pid):
        result.status = "pass"
    else:
        result.status = "crash"
        reports = sim.crash_reports(app.app.stem, started)
        result.artifacts["crash_reports"] = [str(p) for p in reports]
        result.message = "앱 실행 직후 프로세스가 종료되었습니다." + (f" 크래시 리포트: {reports[0]}" if reports else "")
