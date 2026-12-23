"""Sandbox configuration as plain Python. Edit this, or build instances in code."""

from dataclasses import dataclass, field

from microsandbox import Destination, Network, NetworkPolicy, Rule, TlsConfig


@dataclass(frozen=True)
class SandboxConfig:
    name: str = "starter"
    image: str = "python:3.13-alpine"
    cpus: int = 1
    memory_mib: int = 512
    env: dict[str, str] = field(default_factory=dict)
    # Domains the guest may reach. Empty means no network at all.
    allowed_domains: tuple[str, ...] = ()
    # Hard cap on the sandbox lifetime, in seconds.
    max_duration_s: int = 600

    def network(self) -> Network:
        if not self.allowed_domains:
            return Network.none()
        rules = (
            *Rule.allow_dns(),
            *(Rule.allow(destination=Destination.domain(d)) for d in self.allowed_domains),
        )
        # NetworkPolicy denies egress unless a rule allows it.
        # Strict mode (the default) has to see the hostname inside HTTPS, so the
        # host intercepts TLS. Without this, allowed HTTPS requests fail too.
        return Network(policy=NetworkPolicy(rules=rules), tls=TlsConfig())

    def create_kwargs(self) -> dict:
        return {
            "image": self.image,
            "cpus": self.cpus,
            "memory": self.memory_mib,
            "env": self.env,
            "network": self.network(),
            "max_duration": self.max_duration_s,
            # Replace a leftover sandbox of the same name.
            "replace": True,
        }
