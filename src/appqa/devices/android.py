import platform
import re
import subprocess
import time
from pathlib import Path

from .. import env, sh

AVD_HOME = Path.home() / ".android/avd"


def _abi() -> str:
    return "arm64-v8a" if platform.machine() == "arm64" else "x86_64"


class AndroidDevice:
    def __init__(self, serial: str):
        self.serial = serial

    def adb(self, *args) -> str:
        return sh.run([env.adb(), "-s", self.serial, *args])

    @classmethod
    def ensure(cls, avd: str | None = None, api: int | None = None, timeout: int = 180) -> tuple["AndroidDevice", str]:
        """API 레벨에 맞는 기기를 준비한다. 반환: (기기, 경고 메시지)

        우선순위: avd 지정 > 같은 API 기기/AVD > 같은 API AVD 자동 생성 > 더 높은 API 중 가장 낮은 AVD
        """
        running = {s: cls(s).api_level() for s in cls._online_serials()}
        if not avd and (api is None and running):
            return cls(next(iter(running))), ""
        if not avd:
            for serial, level in running.items():
                if level == api:
                    return cls(serial), ""

        avds = cls._avds()
        warning = ""
        if avd:
            if avd not in avds:
                raise sh.CommandError(f"AVD '{avd}'가 없습니다. (목록: {', '.join(avds) or '없음'})")
        else:
            candidates = sorted((level, name) for name, level in avds.items() if api is None or level >= api)
            exact = [name for level, name in candidates if level == api]
            if exact:
                avd = exact[0]
            elif api is not None and cls._system_image(api):
                avd = cls._create_avd(api)
            elif candidates:
                avd = candidates[0][1]
                warning = (
                    f"API {api} 에뮬레이터가 없어 API {candidates[0][0]} ({avd})에서 테스트했습니다. "
                    f"정확한 버전으로 테스트하려면: sdkmanager \"system-images;android-{api};google_apis;{_abi()}\""
                )
            else:
                raise sh.CommandError(
                    f"API {api} 이상인 AVD가 없습니다. "
                    f"sdkmanager \"system-images;android-{api};google_apis;{_abi()}\" 로 이미지를 설치하세요."
                )

        for serial in running:
            if cls(serial).avd_name() == avd:
                return cls(serial), warning

        subprocess.Popen(
            [env.emulator(), "-avd", avd, "-no-snapshot-save"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        deadline = time.time() + timeout
        while time.time() < deadline:
            for serial in cls._online_serials():
                if serial not in running:
                    device = cls(serial)
                    if device.adb("shell", "getprop", "sys.boot_completed").strip() == "1":
                        return device, warning
            time.sleep(3)
        raise sh.CommandError(f"에뮬레이터 '{avd}' 부팅이 {timeout}초 안에 끝나지 않았습니다.")

    def api_level(self) -> int:
        return int(self.adb("shell", "getprop", "ro.build.version.sdk").strip())

    def avd_name(self) -> str | None:
        if not self.serial.startswith("emulator-"):
            return None
        return self.adb("emu", "avd", "name").splitlines()[0].strip()

    @staticmethod
    def _avds() -> dict[str, int]:
        """AVD 이름 → API 레벨."""
        result = {}
        for name in sh.run([env.emulator(), "-list-avds"]).split():
            ini = AVD_HOME / f"{name}.ini"
            m = re.search(r"^path\s*=\s*(.+)$", ini.read_text(), re.M) if ini.exists() else None
            avd_dir = Path(m.group(1).strip()) if m else AVD_HOME / f"{name}.avd"
            config = avd_dir / "config.ini"
            m = re.search(r"android-(\d+)", config.read_text()) if config.exists() else None
            if m:
                result[name] = int(m.group(1))
        return result

    @staticmethod
    def _system_image(api: int) -> str | None:
        """설치된 시스템 이미지의 sdkmanager 경로 (예: system-images;android-24;google_apis;arm64-v8a)."""
        for d in sorted((env.android_sdk() / f"system-images/android-{api}").glob(f"*/{_abi()}")):
            return f"system-images;android-{api};{d.parent.name};{_abi()}"
        return None

    @classmethod
    def _create_avd(cls, api: int) -> str:
        name = f"appqa_api{api}"
        proc = subprocess.run(
            [env.avdmanager(), "create", "avd", "-n", name, "-k", cls._system_image(api), "-d", "pixel_6", "--force"],
            input="no\n", capture_output=True, text=True, env=env.build_env(),
        )
        if proc.returncode != 0:
            raise sh.CommandError(f"API {api} AVD 생성 실패\n{proc.stderr or proc.stdout}")
        return name

    @staticmethod
    def _online_serials() -> list[str]:
        lines = sh.run([env.adb(), "devices"]).splitlines()[1:]
        return [l.split()[0] for l in lines if l.strip().endswith("device")]

    def install(self, apk: Path):
        self.adb("install", "-r", "-t", apk)

    def launch(self, package: str):
        self.adb("logcat", "-c")
        # monkey는 실행에 성공해도 오류 코드를 돌려주는 경우가 있어, 런처 Activity를 찾아 직접 실행한다.
        out = self.adb("shell", "cmd", "package", "resolve-activity", "--brief",
                       "-c", "android.intent.category.LAUNCHER", package)
        activity = out.strip().splitlines()[-1]
        if "/" not in activity:
            raise sh.CommandError(f"{package}의 런처 Activity를 찾지 못했습니다.")
        self.adb("shell", "am", "start", "-W", "-n", activity)

    def is_running(self, package: str) -> bool:
        try:
            return bool(self.adb("shell", "pidof", package).strip())
        except sh.CommandError:
            return False

    def screenshot(self, path: Path):
        self.adb("shell", "screencap", "-p", "/sdcard/appqa.png")
        self.adb("pull", "/sdcard/appqa.png", path)

    def save_logs(self, path: Path):
        path.write_text(self.adb("logcat", "-d", "-v", "time"))

    def crash_log(self) -> str:
        """크래시 버퍼의 내용 (앱이 죽었을 때 원인 파악용)."""
        return self.adb("logcat", "-d", "-b", "crash").strip()
