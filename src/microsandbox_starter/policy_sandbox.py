"""Create a sandbox whose whole configuration comes from OPA (see policy/)."""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

from microsandbox import Destination, Network, NetworkPolicy, Protocol, Rule, Sandbox, TlsConfig

POLICY_DIR = Path(__file__).parents[2] / "policy"

PROBE = """
import urllib.request
for url in ("https://pypi.org/simple/", "http://pypi.org/simple/", "https://example.com/"):
    try:
        urllib.request.urlopen(url, timeout=10)
        print("allowed", url)
    except OSError:
        print("blocked", url)
"""


def decide(profile: str) -> dict:
    """Ask OPA for the config. Any failure raises, so nothing is created."""
    output = subprocess.run(
        ["opa", "eval", "--format", "json", "--data", str(POLICY_DIR),
         "--stdin-input", "data.sandbox.decision"],
        input=json.dumps({"profile": profile}),
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(output)["result"][0]["expressions"][0]["value"]


def create_kwargs(config: dict) -> dict:
    rules = tuple(
        Rule.allow(destination=Destination.domain(d), protocol=Protocol.TCP, port=443)
        for d in config["domains"]
    )
    network = Network(policy=NetworkPolicy(rules=rules), tls=TlsConfig()) if rules else Network.none()
    return {
        "image": config["image"],
        "cpus": config["cpus"],
        "memory": config["memory_mib"],
        "max_duration": config["max_duration_s"],
        "network": network,
    }


async def run(profile: str, config: dict) -> None:
    name = f"policy-{profile}"
    sandbox = await Sandbox.create(name, **create_kwargs(config), replace=True)
    try:
        result = await sandbox.exec("python3", ["-c", PROBE], timeout=60.0)
        print(result.stdout_text, end="")
    finally:
        await sandbox.stop()
        await Sandbox.remove(name)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: policy-sandbox PROFILE")
    decision = decide(sys.argv[1])
    if not decision["allow"]:
        raise SystemExit("refused by policy: " + "; ".join(decision["deny"]))
    asyncio.run(run(sys.argv[1], decision["config"]))
