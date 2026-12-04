"""로컬 웹 대시보드: 프로젝트 등록·환경 설정·테스트 실행·결과 확인."""

import json
import subprocess
import threading
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .. import agents as agents_mod
from .. import config as config_mod
from .. import project as project_mod
from .. import runner, sh
from .. import specs as specs_mod
from ..devices.android import AndroidDevice
from ..devices.ios import IosSimulator
from ..env import EnvError

RUNS_DIR = Path("runs")
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="appqa")


@dataclass
class Job:
    project: str
    platforms: list[str]
    out_dir: str
    status: str = "running"  # running | done | failed
    log: list[str] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)


_job: Job | None = None
_job_lock = threading.Lock()


def _config(name: str) -> config_mod.ProjectConfig:
    file = config_mod.PROJECTS_DIR / f"{name}.toml"
    if not file.exists():
        raise HTTPException(404, f"등록되지 않은 프로젝트입니다: {name}")
    return config_mod.ProjectConfig.load(file)


def _project_view(c: config_mod.ProjectConfig) -> dict:
    try:
        p = project_mod.detect(c.path)
        kind, platforms, error = p.kind, p.platforms, None
    except ValueError as e:
        kind, platforms, error = None, [], str(e)
    return {
        "name": c.name, "path": str(c.path), "kind": kind, "platforms": platforms, "error": error,
        "wait": c.wait, "agent": c.agent, "android": asdict(c.android), "ios": asdict(c.ios),
        "specs": [_spec_view(c, s) for s in c.specs],
    }


def _spec_view(c: config_mod.ProjectConfig, spec: dict) -> dict:
    if spec["type"] != "file":
        return spec
    path = c.spec_dir / spec["path"]
    return {**spec, "exists": path.exists(), "size": path.stat().st_size if path.exists() else 0}


# ---- 프로젝트 ----

@app.get("/api/projects")
def list_projects():
    files = sorted(config_mod.PROJECTS_DIR.glob("*.toml"))
    return [_project_view(config_mod.ProjectConfig.load(f)) for f in files]


class NewProject(BaseModel):
    path: str
    name: str | None = None


@app.post("/api/projects")
def create_project(body: NewProject):
    try:
        p = project_mod.detect(Path(body.path))
    except ValueError as e:
        raise HTTPException(400, str(e))
    c = config_mod.from_project(p, body.name or None)
    if c.file.exists():
        raise HTTPException(409, f"같은 이름의 프로젝트가 이미 있습니다: {c.name}")
    c.save()
    return _project_view(c)


class ProjectSettings(BaseModel):
    wait: float = 5.0
    agent: str = agents_mod.DEFAULT_AGENT
    android: config_mod.AndroidConfig
    ios: config_mod.IosConfig


@app.put("/api/projects/{name}")
def update_project(name: str, body: ProjectSettings):
    c = _config(name)
    c.wait = body.wait
    c.agent = body.agent
    # 빈 문자열은 "설정 안 함"으로 저장한다.
    c.android = config_mod.AndroidConfig(**{k: v or None for k, v in asdict(body.android).items()})
    c.ios = config_mod.IosConfig(**{k: v or None for k, v in asdict(body.ios).items()})
    c.save()
    return _project_view(c)


@app.delete("/api/projects/{name}")
def delete_project(name: str):
    _config(name).file.unlink()
    return {"ok": True}


@app.post("/api/pick-folder")
def pick_folder():
    """macOS 폴더 선택 창을 띄워 경로를 받는다."""
    proc = subprocess.run(
        ["osascript", "-e", 'POSIX path of (choose folder with prompt "테스트할 앱 프로젝트 폴더를 선택하세요")'],
        capture_output=True, text=True,
    )
    return {"path": proc.stdout.strip().rstrip("/") or None}


# ---- 기획서 ----

@app.post("/api/projects/{name}/specs/files")
def upload_specs(name: str, files: list[UploadFile]):
    c = _config(name)
    errors = []
    for f in files:
        try:
            specs_mod.add_file(c, f.filename, f.file)
        except specs_mod.SpecError as e:
            errors.append(str(e))
    return {"project": _project_view(c), "errors": errors}


class FigmaSpec(BaseModel):
    url: str


@app.post("/api/projects/{name}/specs/figma")
def add_figma_spec(name: str, body: FigmaSpec):
    c = _config(name)
    try:
        _, warning = specs_mod.add_figma(c, body.url)
    except specs_mod.SpecError as e:
        raise HTTPException(400, str(e))
    return {"project": _project_view(c), "warning": warning}


@app.delete("/api/projects/{name}/specs/{index}")
def delete_spec(name: str, index: int):
    c = _config(name)
    try:
        specs_mod.remove(c, index)
    except specs_mod.SpecError as e:
        raise HTTPException(404, str(e))
    return _project_view(c)


@app.get("/api/projects/{name}/specs/{index}/file")
def spec_file(name: str, index: int):
    try:
        path = specs_mod.file_path(_config(name), index)
    except specs_mod.SpecError as e:
        raise HTTPException(404, str(e))
    if not path.exists():
        raise HTTPException(404, "기획서 파일이 없습니다.")
    # 브라우저에서 바로 열리도록 inline으로 보낸다.
    return FileResponse(path, filename=path.name, content_disposition_type="inline")


# ---- 전역 설정 ----

@app.get("/api/settings")
def get_settings():
    return {"figma_token_set": bool(specs_mod.figma_token())}


class Settings(BaseModel):
    figma_token: str | None = None


@app.put("/api/settings")
def put_settings(body: Settings):
    settings = specs_mod.load_settings()
    if body.figma_token is not None:
        settings["figma_token"] = body.figma_token.strip() or None
    specs_mod.save_settings(settings)
    return get_settings()


# ---- AI 에이전트 ----

@app.get("/api/agents")
def list_agents(refresh: bool = False):
    if refresh:
        agents_mod.installed.cache_clear()
    return {
        "default": agents_mod.DEFAULT_AGENT,
        "installed": [asdict(a) for a in agents_mod.installed()],
        "known": [{"id": s.id, "name": s.name} for s in agents_mod.KNOWN_AGENTS],
    }


# ---- 기기 ----

@app.get("/api/devices")
def devices():
    result = {"avds": [], "ios_runtimes": [], "simulators": [], "errors": []}
    try:
        result["avds"] = [{"name": n, "api": a} for n, a in sorted(AndroidDevice._avds().items())]
    except (sh.CommandError, EnvError) as e:
        result["errors"].append(f"Android: {e}")
    try:
        runtimes = json.loads(IosSimulator.simctl("list", "runtimes", "-j"))["runtimes"]
        ios = [r for r in runtimes if r["isAvailable"] and r["platform"] == "iOS"]
        result["ios_runtimes"] = sorted({r["version"] for r in ios}, key=config_mod._version)
        devs = json.loads(IosSimulator.simctl("list", "devices", "available", "-j"))["devices"]
        result["simulators"] = [
            {"name": d["name"], "udid": d["udid"], "os": r["version"]}
            for r in ios for d in devs.get(r["identifier"], []) if d["name"].startswith("iPhone")
        ]
    except sh.CommandError as e:
        result["errors"].append(f"iOS: {e}")
    return result


# ---- 실행 ----

class RunRequest(BaseModel):
    platform: str = "all"


@app.post("/api/projects/{name}/run")
def start_run(name: str, body: RunRequest):
    global _job
    c = _config(name)
    try:
        p = project_mod.detect(c.path)
    except ValueError as e:
        raise HTTPException(400, str(e))
    platforms = p.platforms if body.platform == "all" else [body.platform]
    if any(x not in p.platforms for x in platforms):
        raise HTTPException(400, f"이 프로젝트에는 {body.platform} 프로젝트가 없습니다.")

    with _job_lock:
        if _job and _job.status == "running":
            raise HTTPException(409, f"이미 '{_job.project}' 테스트가 실행 중입니다.")
        out_dir = RUNS_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{c.name}"
        _job = job = Job(c.name, platforms, out_dir.name)

    def work():
        try:
            results = runner.run(p, platforms, out_dir, c, on_step=job.log.append)
            job.status = "done" if all(r.status == "pass" for r in results) else "failed"
        except Exception:
            job.log.append(traceback.format_exc())
            job.status = "failed"

    threading.Thread(target=work, daemon=True).start()
    return asdict(job)


@app.get("/api/job")
def current_job(since: int = 0):
    if _job is None:
        return None
    return {**asdict(_job), "log": _job.log[since:], "log_size": len(_job.log)}


@app.get("/api/runs")
def list_runs(project: str | None = None, limit: int = 20):
    runs = []
    for summary in sorted(RUNS_DIR.glob("*/summary.json"), reverse=True):
        data = json.loads(summary.read_text())
        name = data.get("name") or summary.parent.name.split("-", 2)[-1]
        if project and name != project:
            continue
        for r in data["results"]:
            r["artifacts"] = {k: _url(v) for k, v in r["artifacts"].items() if _url(v)}
        runs.append({"id": summary.parent.name, "name": name, **data})
        if len(runs) >= limit:
            break
    return runs


def _url(path) -> str | None:
    """runs 폴더 안의 결과 파일만 웹에서 열 수 있게 URL로 바꾼다."""
    if not isinstance(path, str):
        return None
    try:
        return "/runs/" + str(Path(path).resolve().relative_to(RUNS_DIR.resolve()))
    except ValueError:
        return None


RUNS_DIR.mkdir(exist_ok=True)
app.mount("/runs", StaticFiles(directory=RUNS_DIR), name="runs")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
