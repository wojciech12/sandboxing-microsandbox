"""Run Claude Code inside a persistent microsandbox."""

import argparse
import asyncio
import fcntl
import hashlib
import os
import re
import shlex
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from microsandbox import (
    HostPermissions,
    Patch,
    Sandbox,
    SandboxNotFoundError,
    Secret,
    SecretSubstitution,
    Volume,
)

from .config import SandboxConfig

WORKSPACE = "/workspace"
TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"
DEFAULT_IMAGE = "node:24"
CLONES = Path.home() / "claude-clones"
MSB_HOME = Path(os.environ.get("MSB_HOME", Path.home() / ".microsandbox")).resolve()


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def hostname(value: str) -> str:
    """Reject URLs, ports and wildcards, which would silently never match."""
    label = r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
    if not re.fullmatch(rf"({label}\.)+{label}", value, re.IGNORECASE):
        raise argparse.ArgumentTypeError(
            f"{value!r} is not an exact hostname, such as pypi.org"
        )
    return value.lower()


def claude_config(
    workspace: Path | None,
    token: str | None = None,
    image: str = DEFAULT_IMAGE,
    extra_domains: tuple[str, ...] = (),
) -> SandboxConfig:
    # One sandbox per folder, image and domain list: all are fixed at creation.
    name = "claude"
    volumes = {}
    if workspace:
        name += "-" + short_hash(str(workspace))
        # MIRROR applies guest file modes to the host files. The default leaves
        # edited files at 0600 and drops their executable bits.
        volumes[WORKSPACE] = Volume.bind(
            str(workspace), host_permissions=HostPermissions.MIRROR
        )
    if image != DEFAULT_IMAGE or extra_domains:
        name += "-" + short_hash("\n".join((image, *sorted(extra_domains))))
    secrets = ()
    # /login
    login_domains = ("platform.claude.com", "claude.ai")
    if token:
        name += "-token"
        login_domains = ()
        secrets = (
            Secret.env(
                TOKEN_VAR,
                value=token,
                allow=["api.anthropic.com"],
                # Only this header. Substituting in every header lets the guest
                # get the real token echoed back in a response.
                substitution=SecretSubstitution(header_fields=("authorization",)),
            ),
        )
    return SandboxConfig(
        name=name,
        image=image,
        cpus=2,
        memory_mib=4096,
        env={
            # Lets --dangerously-skip-permissions work as root.
            "IS_SANDBOX": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        },
        allowed_domains=(
            "api.anthropic.com",
            *login_domains,
            # installing Claude Code
            "registry.npmjs.org",
            *extra_domains,
        ),
        volumes=volumes,
        secrets=secrets,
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


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def disposable_clone(repo: Path) -> Path:
    """Clone repo for the sandbox to work in, or reuse the earlier clone.

    Git is never run inside an existing clone: the sandbox can edit its config and
    hooks, which would then execute on the host.
    """
    clone = CLONES / f"{repo.name}-{short_hash(str(repo))}"
    if clone.exists():
        print(f"Reusing {clone} (delete it to start from a fresh clone).")
        return clone
    CLONES.mkdir(exist_ok=True)
    subprocess.run(
        ["git", "clone", "--no-local", "--single-branch", "--no-tags", "--", str(repo), str(clone)],
        check=True,
    )
    # Commits in the guest need an identity. Safe only now, before the first mount.
    for key in ("user.name", "user.email"):
        if value := git(repo, "config", key):
            git(clone, "config", key, value)
    return clone


def fetch_instructions(repo: Path, clone: Path) -> str:
    return f"""
To review Claude's commits (do not run git inside the clone):
  cd {shlex.quote(str(repo))}
  git -c fetch.fsckObjects=true fetch --no-tags {shlex.quote(str(clone))} +HEAD:claude-work
  git log -p HEAD..claude-work"""


def check_token_unchanged(name: str, token: str, exists: bool) -> None:
    """Secrets are fixed at creation, so a new token needs a new sandbox."""
    record = MSB_HOME / f"{name}.token-sha256"
    digest = hashlib.sha256(token.encode()).hexdigest()
    if not exists:
        record.write_text(digest)
    elif not record.exists() or record.read_text() != digest:
        raise SystemExit(
            f"{TOKEN_VAR} changed since sandbox '{name}' was created. "
            f"Remove it with: uv run msb remove {name}"
        )


async def run(
    config: SandboxConfig, workspace: Path | None, claude_args: list[str], token: str | None
) -> int:
    kwargs = config.create_kwargs()
    if token:
        try:
            await Sandbox.get(config.name)
            exists = True
        except SandboxNotFoundError:
            exists = False
        check_token_unchanged(config.name, token, exists)
        # Skips the first-run login screen, which the token makes unnecessary.
        kwargs["patches"] = [
            Patch.text("/root/.claude.json", '{"hasCompletedOnboarding": true}', replace=True)
        ]
    # Creates the sandbox the first time, then reuses its disk (and your login).
    sandbox = await Sandbox.connect_or_create(config.name, **kwargs)
    try:
        if (await sandbox.shell("command -v claude")).exit_code != 0:
            print("Installing Claude Code (first run only)...")
            result = await sandbox.shell("npm install -g @anthropic-ai/claude-code")
            if result.exit_code != 0:
                raise RuntimeError(result.stderr_text)
        # Without a mount, the image may not have the folder.
        await sandbox.shell(f"mkdir -p {WORKSPACE}")
        return await sandbox.attach("claude", claude_args, cwd=WORKSPACE)
    finally:
        await sandbox.stop()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Claude Code in a microsandbox. Other arguments go to claude."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "-w", "--workspace", type=Path, help="host folder to mount read-write"
    )
    source.add_argument(
        "--clone", type=Path, metavar="REPO", help="work in a disposable clone of REPO"
    )
    parser.add_argument(
        "--image",
        default=DEFAULT_IMAGE,
        help="sandbox image, with Claude Code or npm in it (default: %(default)s)",
    )
    parser.add_argument(
        "--allow-domain",
        action="append",
        type=hostname,
        default=[],
        metavar="DOMAIN",
        help="let the sandbox reach this exact hostname too (repeatable)",
    )
    args, claude_args = parser.parse_known_args()
    workspace = args.workspace.resolve(strict=True) if args.workspace else None
    if workspace and unsafe_workspace(workspace):
        parser.error(f"refusing to mount {workspace}: choose a project folder")
    repo = None
    if args.clone:
        top = git(args.clone, "rev-parse", "--show-toplevel")
        if not top:
            parser.error(f"{args.clone} is not a git repository")
        repo = Path(top).resolve()
        if repo.is_relative_to(CLONES.resolve()):
            parser.error("--clone needs your own repository, not a sandbox clone")
        workspace = disposable_clone(repo).resolve()
    token = os.environ.get(TOKEN_VAR)
    config = claude_config(workspace, token, args.image, tuple(args.allow_domain))
    with session_lock(config.name):
        code = asyncio.run(run(config, workspace, claude_args, token))
    if repo:
        print(fetch_instructions(repo, workspace))
    raise SystemExit(code)
