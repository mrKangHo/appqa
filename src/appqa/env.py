import os
from pathlib import Path


class EnvError(RuntimeError):
    pass


def android_sdk() -> Path:
    for c in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"), Path.home() / "Library/Android/sdk"):
        if c and Path(c).is_dir():
            return Path(c)
    raise EnvError("Android SDK를 찾을 수 없습니다. ANDROID_HOME을 설정하세요.")


def adb() -> Path:
    return android_sdk() / "platform-tools/adb"


def emulator() -> Path:
    return android_sdk() / "emulator/emulator"


def avdmanager() -> Path:
    tools = sorted((android_sdk() / "cmdline-tools").glob("*/bin/avdmanager"))
    if not tools:
        raise EnvError("cmdline-tools의 avdmanager를 찾을 수 없습니다. Android Studio SDK Manager에서 설치하세요.")
    return tools[-1]


def aapt2() -> Path:
    tools = sorted((android_sdk() / "build-tools").glob("*/aapt2"))
    if not tools:
        raise EnvError("build-tools의 aapt2를 찾을 수 없습니다.")
    return tools[-1]


def java_home() -> Path:
    for c in (os.environ.get("JAVA_HOME"), "/Applications/Android Studio.app/Contents/jbr/Contents/Home"):
        if c and (Path(c) / "bin/java").exists():
            return Path(c)
    raise EnvError("JDK를 찾을 수 없습니다. JAVA_HOME을 설정하거나 Android Studio를 설치하세요.")


def build_env() -> dict:
    """Gradle/Flutter 빌드에 필요한 JAVA_HOME, ANDROID_HOME을 채운 환경 변수."""
    env = dict(os.environ)
    env.setdefault("ANDROID_HOME", str(android_sdk()))
    try:
        env.setdefault("JAVA_HOME", str(java_home()))
    except EnvError:
        pass
    return env
