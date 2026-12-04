import json
import os
import re
from pathlib import Path

from .. import sh


class IosSimulator:
    def __init__(self, udid: str, name: str):
        self.udid = udid
        self.name = name

    @staticmethod
    def simctl(*args) -> str:
        return sh.run(["xcrun", "simctl", *args])

    @classmethod
    def ensure(cls, name: str | None = None, min_os: str | None = None) -> tuple["IosSimulator", str]:
        """iOS 버전에 맞는 시뮬레이터를 준비한다. 반환: (시뮬레이터, 경고 메시지)

        우선순위: name 지정 > min_os와 같은 메이저 버전 런타임 > 더 높은 버전 중 가장 낮은 런타임
        """
        runtimes = sorted(
            (r for r in json.loads(cls.simctl("list", "runtimes", "-j"))["runtimes"]
             if r["isAvailable"] and r["platform"] == "iOS"),
            key=lambda r: _version(r["version"]),
        )
        devices = json.loads(cls.simctl("list", "devices", "available", "-j"))["devices"]
        warning = ""

        if name:
            candidates = [d for ds in devices.values() for d in ds if name in (d["name"], d["udid"])]
            if not candidates:
                raise sh.CommandError(f"시뮬레이터 '{name}'를 찾지 못했습니다.")
            runtime = None
        else:
            if not runtimes:
                raise sh.CommandError("설치된 iOS 시뮬레이터 런타임이 없습니다. Xcode에서 iOS 런타임을 설치하세요.")
            if min_os:
                major = _version(min_os)[0]
                newer = [r for r in runtimes if _version(r["version"])[0] >= major]
                if not newer:
                    raise sh.CommandError(f"iOS {min_os} 이상 런타임이 없습니다. (설치됨: {', '.join(r['version'] for r in runtimes)})")
                runtime = newer[0]
                if _version(runtime["version"])[0] != major:
                    warning = (
                        f"iOS {min_os} 런타임이 없어 iOS {runtime['version']}에서 테스트했습니다. "
                        f"정확한 버전으로 테스트하려면: xcodebuild -downloadPlatform iOS -buildVersion {min_os}"
                    )
            else:
                runtime = runtimes[-1]
            iphones = [d for d in devices.get(runtime["identifier"], []) if d["name"].startswith("iPhone")]
            candidates = sorted(iphones, key=lambda d: d["state"] != "Booted")

        # 목록에는 있지만 데이터가 손상된 시뮬레이터가 있을 수 있어, 부팅에 실패하면 다음 후보를 시도한다.
        errors = []
        for device in candidates:
            try:
                return cls._boot(device), warning
            except sh.CommandError as e:
                errors.append(str(e))
        if runtime is None:
            raise sh.CommandError("\n".join(errors))
        return cls._boot(cls._create(runtime)), warning

    @classmethod
    def _boot(cls, device: dict) -> "IosSimulator":
        if device["state"] != "Booted":
            cls.simctl("boot", device["udid"])
        cls.simctl("bootstatus", device["udid"], "-b")
        sh.run(["open", "-a", "Simulator"])
        return cls(device["udid"], device["name"])

    @classmethod
    def _create(cls, runtime: dict) -> dict:
        # supportedDeviceTypes는 최신 기종이 앞에 온다.
        types = [t for t in runtime.get("supportedDeviceTypes", []) if t.get("productFamily") == "iPhone"]
        if not types:
            raise sh.CommandError(f"iOS {runtime['version']} 런타임에서 만들 수 있는 iPhone 기종이 없습니다.")
        name = f"appqa {types[0]['name']}"
        udid = cls.simctl("create", name, types[0]["identifier"], runtime["identifier"]).strip()
        return {"udid": udid, "name": name, "state": "Shutdown"}

    def os_version(self) -> str:
        return sh.run(["xcrun", "simctl", "getenv", self.udid, "SIMULATOR_RUNTIME_VERSION"]).strip()

    def install(self, app: Path):
        self.simctl("install", self.udid, app)

    def launch(self, bundle_id: str) -> int:
        out = self.simctl("launch", "--terminate-running-process", self.udid, bundle_id)
        return int(re.search(r"(\d+)\s*$", out.strip()).group(1))

    @staticmethod
    def is_running(pid: int) -> bool:
        # 시뮬레이터 앱은 호스트(macOS) 프로세스로 실행된다.
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False

    def screenshot(self, path: Path):
        self.simctl("io", self.udid, "screenshot", path)

    def crash_reports(self, app_name: str, since: float) -> list[Path]:
        reports = Path.home() / "Library/Logs/DiagnosticReports"
        return [p for p in reports.glob(f"{app_name}*.ips") if p.stat().st_mtime >= since]


def _version(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))
