from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from . import agents as agents_mod
from . import config as config_mod
from . import project as project_mod
from . import runner

app = typer.Typer(no_args_is_help=True, help="기획서 기반 Android/iOS 앱 자동 QA 도구")


def _load(path: Path) -> project_mod.Project:
    try:
        return project_mod.detect(path)
    except ValueError as e:
        typer.secho(str(e), fg="red")
        raise typer.Exit(1)


def _check_agent(agent_id: str):
    if agent_id not in {a.id for a in agents_mod.installed()}:
        typer.secho(f"'{agent_id}' 에이전트가 설치되어 있지 않습니다. `appqa agents`로 목록을 확인하세요.", fg="red")
        raise typer.Exit(1)


@app.command()
def agents():
    """이 맥에 설치된 AI 에이전트를 보여준다."""
    found = agents_mod.installed()
    if not found:
        typer.echo("설치된 AI 에이전트가 없습니다.")
    for a in found:
        mark = " (기본)" if a.id == agents_mod.DEFAULT_AGENT else ""
        typer.echo(f"{a.id:10} {a.name + mark:24} {a.version:40} {a.path}")


@app.command()
def detect(path: Annotated[Path, typer.Argument(help="앱 프로젝트 경로")]):
    """프로젝트 종류와 테스트 가능한 플랫폼을 확인한다."""
    p = _load(path)
    typer.echo(f"경로:     {p.path}")
    typer.echo(f"종류:     {p.kind}")
    typer.echo(f"Android:  {p.android_dir or '-'}")
    typer.echo(f"iOS:      {p.ios_dir or '-'}")


@app.command()
def init(
    path: Annotated[Path, typer.Argument(help="앱 프로젝트 경로")],
    name: Annotated[str | None, typer.Option(help="프로젝트 이름 (기본: 폴더명)")] = None,
    android_min_os: Annotated[int | None, typer.Option(help="테스트할 최소 Android API 레벨")] = None,
    ios_min_os: Annotated[str | None, typer.Option(help="테스트할 최소 iOS 버전 (예: 15.0)")] = None,
    agent: Annotated[str, typer.Option(help="AI 에이전트 (appqa agents로 확인)")] = agents_mod.DEFAULT_AGENT,
    force: Annotated[bool, typer.Option(help="기존 설정 덮어쓰기")] = False,
):
    """프로젝트를 등록하고 테스트 환경 설정 파일(projects/<이름>.toml)을 만든다."""
    p = _load(path)
    _check_agent(agent)
    config = config_mod.from_project(p, name)
    config.agent = agent
    if android_min_os is not None:
        config.android.min_os = android_min_os
    if ios_min_os is not None:
        config.ios.min_os = ios_min_os
    if config.file.exists() and not force:
        typer.secho(f"이미 설정이 있습니다: {config.file} (덮어쓰려면 --force)", fg="yellow")
        raise typer.Exit(1)
    config.save()

    typer.echo(f"설정 파일: {config.file}")
    typer.echo(f"  AI 에이전트:     {agents_mod.name_of(config.agent)}")
    if p.android_dir:
        typer.echo(f"  Android 최소 OS: {f'API {config.android.min_os}' if config.android.min_os else '앱 minSdk 사용 (빌드 후 결정)'}")
    if p.ios_dir:
        typer.echo(f"  iOS 최소 OS:     {f'iOS {config.ios.min_os}' if config.ios.min_os else '앱 MinimumOSVersion 사용 (빌드 후 결정)'}")
    typer.echo("파일을 직접 수정해 AVD·시뮬레이터·scheme 등을 바꿀 수 있습니다.")


@app.command()
def projects():
    """등록된 프로젝트와 환경 설정을 보여준다."""
    files = sorted(config_mod.PROJECTS_DIR.glob("*.toml"))
    if not files:
        typer.echo("등록된 프로젝트가 없습니다. `appqa init <경로>`로 등록하세요.")
    for file in files:
        c = config_mod.ProjectConfig.load(file)
        android = f"API {c.android.min_os}" if c.android.min_os else "앱 기본값"
        ios = f"iOS {c.ios.min_os}" if c.ios.min_os else "앱 기본값"
        typer.echo(f"{c.name:20} {agents_mod.name_of(c.agent):14} Android {android:10} iOS {ios:10} {c.path}")


@app.command()
def run(
    target: Annotated[str, typer.Argument(help="등록된 프로젝트 이름 또는 앱 프로젝트 경로")],
    platform: Annotated[str, typer.Option(help="android | ios | all")] = "all",
    android_min_os: Annotated[int | None, typer.Option(help="이번 실행만 Android API 레벨 변경")] = None,
    ios_min_os: Annotated[str | None, typer.Option(help="이번 실행만 iOS 버전 변경")] = None,
    agent: Annotated[str | None, typer.Option(help="이번 실행만 AI 에이전트 변경")] = None,
    out: Annotated[Path, typer.Option(help="결과 저장 폴더")] = Path("runs"),
):
    """프로젝트를 빌드해 설정된 최소 OS 기기에 설치·실행하고, 결과(스크린샷·로그·크래시)를 수집한다."""
    config = config_mod.find(target)
    if config is None:
        if not Path(target).expanduser().is_dir():
            typer.secho(f"등록된 프로젝트나 경로가 아닙니다: {target}", fg="red")
            raise typer.Exit(1)
        config = config_mod.ProjectConfig(Path(target).name, Path(target).expanduser().resolve())
        typer.echo("등록된 설정이 없어 기본값(앱의 최소 OS)으로 실행합니다. `appqa init`으로 등록할 수 있습니다.")
    if android_min_os is not None:
        config.android.min_os = android_min_os
    if ios_min_os is not None:
        config.ios.min_os = ios_min_os
    if agent is not None:
        _check_agent(agent)
        config.agent = agent

    p = _load(config.path)
    platforms = p.platforms if platform == "all" else [platform]
    missing = [x for x in platforms if x not in p.platforms]
    if missing:
        typer.secho(f"이 프로젝트에는 {', '.join(missing)} 프로젝트가 없습니다.", fg="red")
        raise typer.Exit(1)

    out_dir = out / f"{datetime.now():%Y%m%d-%H%M%S}-{config.name}"
    results = runner.run(p, platforms, out_dir, config)

    typer.echo(f"\n결과: {out_dir}")
    colors = {"pass": "green", "crash": "red", "build_failed": "yellow", "error": "red"}
    for r in results:
        os_info = f"{r.os_tested} (목표 {r.os_target})" if r.os_tested else r.os_target
        typer.secho(f"  {r.platform:8} {r.status:13} {r.app_id:30} {os_info}", fg=colors.get(r.status))
        if r.warning:
            typer.secho(f"    주의: {r.warning}", fg="yellow")
        if r.status != "pass" and r.message:
            typer.echo("    " + "\n    ".join(r.message.splitlines()[:15]))
    if any(r.status != "pass" for r in results):
        raise typer.Exit(1)


@app.command()
def gui(
    port: Annotated[int, typer.Option(help="포트")] = 8765,
    open_browser: Annotated[bool, typer.Option("--open/--no-open", help="브라우저 자동 열기")] = True,
):
    """웹 대시보드를 실행한다 (http://127.0.0.1:8765)."""
    import os
    import threading
    import webbrowser

    import uvicorn

    # projects/, runs/ 를 항상 QA 저장소 기준으로 쓰도록 작업 폴더를 맞춘다.
    root = Path(__file__).resolve().parents[2]
    if (root / "pyproject.toml").exists():
        os.chdir(root)

    url = f"http://127.0.0.1:{port}"
    typer.echo(f"appqa 대시보드: {url}  (종료: Ctrl+C)")
    if open_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run("appqa.web.server:app", host="127.0.0.1", port=port, log_level="warning")
