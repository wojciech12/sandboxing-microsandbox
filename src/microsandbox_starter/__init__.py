import asyncio

from microsandbox import Sandbox

from .config import SandboxConfig

PROBE = """
import os, urllib.request
print("GREETING =", os.environ["GREETING"])
for url in ("https://pypi.org/simple/", "https://example.com/"):
    try:
        urllib.request.urlopen(url, timeout=10)
        print("allowed", url)
    except OSError:
        print("blocked", url)
"""


async def run(config: SandboxConfig) -> None:
    sandbox = await Sandbox.create(config.name, **config.create_kwargs(), replace=True)
    try:
        await sandbox.fs.write("/tmp/probe.py", PROBE.encode())
        result = await sandbox.exec("python3", ["/tmp/probe.py"], timeout=60.0)
        print(result.stdout_text, end="")
        if result.exit_code != 0:
            raise RuntimeError(result.stderr_text)
    finally:
        await sandbox.stop()
        await Sandbox.remove(config.name)


def main() -> None:
    config = SandboxConfig(
        env={"GREETING": "hello from microsandbox"},
        allowed_domains=("pypi.org",),
    )
    asyncio.run(run(config))
