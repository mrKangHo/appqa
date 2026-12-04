import subprocess
from pathlib import Path


class CommandError(RuntimeError):
    pass


def run(cmd, *, cwd=None, env=None, log: Path | None = None) -> str:
    """명령을 실행하고 stdout을 반환한다. log를 주면 출력을 파일에 남기고 빈 문자열을 반환한다."""
    cmd = [str(c) for c in cmd]
    if log is None:
        proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        if proc.returncode != 0:
            raise CommandError(f"{' '.join(cmd)}\n{(proc.stderr or proc.stdout).strip()}")
        return proc.stdout

    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        f.write(f"$ {' '.join(cmd)}\n")
        f.flush()
        proc = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
    if proc.returncode != 0:
        tail = "\n".join(log.read_text(errors="replace").splitlines()[-30:])
        raise CommandError(f"{' '.join(cmd)} 실패 (로그: {log})\n{tail}")
    return ""
