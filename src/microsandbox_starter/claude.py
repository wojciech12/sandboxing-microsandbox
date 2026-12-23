"""Run Claude Code inside a persistent microsandbox."""

import argparse
import asyncio
import fcntl
import hashlib
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from microsandbox import HostPermissions, Sandbox, Volume

from .config import SandboxConfig

WORKSPACE = "/workspace"
MSB_HOME = Path(os.environ.get("MSB_HOME", Path.home() / ".microsandbox")).resolve()


def claude_config(workspace: Path | None) -> SandboxConfig:
    # One sandbox per mounted folder, because mounts are fixed at creation.
    name = "claude"
    volumes = {}
    if workspace:
        name += "-" + hashlib.sha256(str(workspace).encode()).hexdigest()[:8]
        # MIRROR applies guest file modes to the host files. The default leaves
        # edited files at 0600 and drops their executable bits.
        volumes[WORKSPACE] = Volume.bind(
            str(workspace), host_permissions=HostPermissions.MIRROR
        )
    return SandboxConfig(
        name=name,
        image="node:24",
        cpus=2,
        memory_mib=4096,
        env={
            # Lets --dangerously-skip-permissions work as root.
            "IS_SANDBOX": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        },
        allowed_domains=(
            "api.anthropic.com",
            # /login
            "platform.claude.com",
            "claude.ai",
            # installing Claude Code
            "registry.npmjs.org",
        ),
        volumes=volumes,
        max_duration_s=None,
    )


def unsafe_workspace(workspace: Path) -> bool:
    """True for /, $HOME and anything else that overlaps microsandbox's own data."""
    # samefile, not ==, because macOS paths are usually case-insensitive.
    protected = (Path.home(), MSB_HOME, *MSB_HOME.parents, *Path.home().parents)
    return workspace.is_relative_to(MSB_HOME) or any(
        p.exists() and workspace.samefile(p) for p in protected
    )


@contextmanager
def session_lock(name: str) -> Iterator[None]:
    """Allow one session per sandbox, since ending a session stops the sandbox."""
    MSB_HOME.mkdir(parents=True, exist_ok=True)
    with open(MSB_HOME / f"{name}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"Sandbox '{name}' is already in use by another session.")
        yield


async def run(workspace: Path | None, claude_args: list[str]) -> int:
    config = claude_config(workspace)
    # Creates the sandbox the first time, then reuses its disk (and your login).
    sandbox = await Sandbox.connect_or_create(config.name, **config.create_kwargs())
    try:
        if (await sandbox.shell("command -v claude")).exit_code != 0:
            print("Installing Claude Code (first run only)...")
            result = await sandbox.shell("npm install -g @anthropic-ai/claude-code")
            if result.exit_code != 0:
                raise RuntimeError(result.stderr_text)
        cwd = WORKSPACE if workspace else "/root"
        return await sandbox.attach("claude", claude_args, cwd=cwd)
    finally:
        await sandbox.stop()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Claude Code in a microsandbox. Other arguments go to claude."
    )
    parser.add_argument(
        "-w", "--workspace", type=Path, help="host folder to mount read-write"
    )
    args, claude_args = parser.parse_known_args()
    workspace = args.workspace.resolve(strict=True) if args.workspace else None
    if workspace and unsafe_workspace(workspace):
        parser.error(f"refusing to mount {workspace}: choose a project folder")
    with session_lock(claude_config(workspace).name):
        code = asyncio.run(run(workspace, claude_args))
    raise SystemExit(code)
