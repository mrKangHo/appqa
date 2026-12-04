"""기획서 분석·테스트 판정에 사용할 AI 에이전트 CLI 감지."""

import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_AGENT = "claude"


@dataclass(frozen=True)
class AgentSpec:
    id: str
    name: str
    binaries: tuple[str, ...]


KNOWN_AGENTS = [
    AgentSpec("claude", "Claude Code", ("claude",)),
    AgentSpec("codex", "Codex CLI", ("codex",)),
    AgentSpec("gemini", "Gemini CLI", ("gemini",)),
    AgentSpec("opencode", "OpenCode", ("opencode",)),
    AgentSpec("cursor", "Cursor Agent", ("cursor-agent",)),
    AgentSpec("copilot", "GitHub Copilot CLI", ("copilot",)),
    AgentSpec("qwen", "Qwen Code", ("qwen",)),
    AgentSpec("aider", "Aider", ("aider",)),
    AgentSpec("goose", "Goose", ("goose",)),
    AgentSpec("amp", "Amp", ("amp",)),
    AgentSpec("droid", "Factory Droid", ("droid",)),
    AgentSpec("hermes", "Hermes Agent", ("hermes", "hermes-agent")),
]

# GUI를 Dock 등에서 실행하면 PATH가 짧을 수 있어 흔한 설치 위치도 함께 찾는다.
EXTRA_DIRS = [
    Path.home() / ".local/bin", Path.home() / ".claude/local", Path.home() / ".npm-global/bin",
    Path.home() / ".bun/bin", Path.home() / ".cargo/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin"),
]


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    path: str
    version: str


def _which(binary: str) -> str | None:
    search = os.pathsep.join([os.environ.get("PATH", ""), *map(str, EXTRA_DIRS)])
    return shutil.which(binary, path=search)


def _version(path: str) -> str:
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except (subprocess.TimeoutExpired, OSError, IndexError):
        return ""


def _detect(spec: AgentSpec) -> Agent | None:
    for binary in spec.binaries:
        if path := _which(binary):
            return Agent(spec.id, spec.name, path, _version(path))
    return None


@lru_cache(maxsize=1)
def installed() -> tuple[Agent, ...]:
    """설치된 에이전트 목록 (KNOWN_AGENTS 순서, 결과는 캐시된다)."""
    with ThreadPoolExecutor() as pool:
        return tuple(a for a in pool.map(_detect, KNOWN_AGENTS) if a)


def name_of(agent_id: str) -> str:
    return next((s.name for s in KNOWN_AGENTS if s.id == agent_id), agent_id)
