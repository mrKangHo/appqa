"""테스트 기준이 되는 기획서(PDF·PPT 파일, Figma 링크) 관리."""

import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import ProjectConfig

FILE_TYPES = {".pdf", ".ppt", ".pptx", ".key", ".png", ".jpg", ".jpeg"}
SETTINGS_FILE = Path(".appqa/settings.json")
FIGMA_URL = re.compile(r"https://(?:www\.)?figma\.com/(?:file|design|proto|board)/([A-Za-z0-9]+)(?:/([^?#]*))?")


class SpecError(ValueError):
    pass


# ---- 전역 설정 (Figma 토큰 등 비밀값) ----

def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_settings(settings: dict):
    SETTINGS_FILE.parent.mkdir(exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2))
    SETTINGS_FILE.chmod(0o600)


def figma_token() -> str | None:
    return load_settings().get("figma_token") or os.environ.get("FIGMA_TOKEN")


# ---- 기획서 추가·삭제 ----

def add_file(config: ProjectConfig, filename: str, src) -> dict:
    """업로드된 파일(src: 파일 객체)을 프로젝트 기획서 폴더에 복사하고 등록한다."""
    name = Path(filename).name
    if Path(name).suffix.lower() not in FILE_TYPES:
        raise SpecError(f"지원하지 않는 형식입니다: {name} (PDF, PPT, Keynote, 이미지)")
    config.spec_dir.mkdir(parents=True, exist_ok=True)
    dest = _unique(config.spec_dir / name)
    with dest.open("wb") as f:
        shutil.copyfileobj(src, f)
    spec = {"type": "file", "title": dest.name, "path": dest.name, "added_at": _now()}
    config.specs.append(spec)
    config.save()
    return spec


def add_figma(config: ProjectConfig, url: str) -> tuple[dict, str]:
    """Figma 링크를 등록한다. 반환: (기획서, 경고 메시지)"""
    m = FIGMA_URL.match(url.strip())
    if not m:
        raise SpecError("Figma 파일 링크가 아닙니다. (예: https://www.figma.com/design/<key>/...)")
    key, slug = m.group(1), m.group(2) or ""
    title, warning = slug.replace("-", " ").strip() or key, ""

    token = figma_token()
    if token:
        title = _figma_file_name(key, token)
    else:
        warning = "Figma 토큰이 없어 링크를 확인하지 못했습니다. 기획서 분석 전에 토큰을 설정하세요."

    spec = {"type": "figma", "title": title, "url": url.strip(), "added_at": _now()}
    config.specs.append(spec)
    config.save()
    return spec, warning


def remove(config: ProjectConfig, index: int):
    if not 0 <= index < len(config.specs):
        raise SpecError("없는 기획서입니다.")
    spec = config.specs.pop(index)
    if spec["type"] == "file":
        (config.spec_dir / spec["path"]).unlink(missing_ok=True)
    config.save()


def file_path(config: ProjectConfig, index: int) -> Path:
    if not 0 <= index < len(config.specs) or config.specs[index]["type"] != "file":
        raise SpecError("없는 기획서 파일입니다.")
    return config.spec_dir / config.specs[index]["path"]


def _figma_file_name(key: str, token: str) -> str:
    req = urllib.request.Request(f"https://api.figma.com/v1/files/{key}?depth=1", headers={"X-Figma-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return json.load(res)["name"]
    except urllib.error.HTTPError as e:
        reason = {403: "토큰이 올바르지 않거나 이 파일에 접근 권한이 없습니다", 404: "파일을 찾을 수 없습니다"}
        raise SpecError(f"Figma 확인 실패: {reason.get(e.code, f'HTTP {e.code}')}")
    except urllib.error.URLError as e:
        raise SpecError(f"Figma에 연결하지 못했습니다: {e.reason}")


def _unique(path: Path) -> Path:
    n = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M")
