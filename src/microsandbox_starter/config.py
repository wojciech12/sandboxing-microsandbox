"""Sandbox configuration as plain Python. Edit this, or build instances in code."""

from dataclasses import dataclass, field

from microsandbox import Destination, MountConfig, Network, NetworkPolicy, Rule, SecretEntry, TlsConfig


@dataclass(frozen=True)
class SandboxConfig:
    name: str = "starter"
    image: str = "python:3.13-alpine"
    cpus: int = 1
    memory_mib: int = 512
    env: dict[str, str] = field(default_factory=dict)
    # Domains the guest may reach. Empty means no network at all.
    allowed_domains: tuple[str, ...] = ()
    # Guest path -> mount, for example {"/workspace": Volume.bind("/host/dir")}.
    volumes: dict[str, MountConfig] = field(default_factory=dict)
    # The guest sees placeholders; real values are filled in on the way out.
    secrets: tuple[SecretEntry, ...] = ()
    # Hard cap on the sandbox lifetime, in seconds. None means no cap.
    max_duration_s: int | None = 600

    def network(self) -> Network:
        if not self.allowed_domains:
            return Network.none()
        # No Rule.allow_dns(): it lets the guest resolve any name, which leaks data
        # through DNS queries. Domain rules already resolve the names they allow.
        rules = tuple(Rule.allow(destination=Destination.domain(d)) for d in self.allowed_domains)
        # NetworkPolicy denies egress unless a rule allows it.
        # Strict mode (the default) has to see the hostname inside HTTPS, so the
        # host intercepts TLS. Without this, allowed HTTPS requests fail too.
        return Network(policy=NetworkPolicy(rules=rules), tls=TlsConfig())

    def create_kwargs(self) -> dict:
        kwargs = {
            "image": self.image,
            "cpus": self.cpus,
            "memory": self.memory_mib,
            "env": self.env,
            "network": self.network(),
            "volumes": self.volumes,
        }
        if self.secrets:
            kwargs["secrets"] = list(self.secrets)
        if self.max_duration_s is not None:
            kwargs["max_duration"] = self.max_duration_s
        return kwargs
