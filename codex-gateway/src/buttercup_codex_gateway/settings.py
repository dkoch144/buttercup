"""Gateway configuration."""

import os
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Configuration read once when the gateway starts."""

    token: str
    database_path: Path
    workspace: Path
    model: str
    host: str = "127.0.0.1"

    @classmethod
    def from_environment(cls) -> "Settings":
        token = os.environ.get("CODEX_GATEWAY_TOKEN", "")
        if not token:
            raise RuntimeError("CODEX_GATEWAY_TOKEN must be set before starting the gateway")
        host = os.environ.get("CODEX_GATEWAY_HOST", "127.0.0.1")
        try:
            address = ip_address(host)
        except ValueError as error:
            raise RuntimeError("CODEX_GATEWAY_HOST must be a local IP address") from error
        if not address.is_private or address.is_unspecified or address.is_multicast:
            raise RuntimeError("CODEX_GATEWAY_HOST must be a loopback or private interface address")
        return cls(
            token=token,
            database_path=Path(os.environ.get("CODEX_GATEWAY_DATABASE", ".codex-gateway.sqlite3")),
            workspace=Path(
                os.environ.get("CODEX_GATEWAY_WORKSPACE", "/tmp/buttercup-codex-gateway-workspace")
            ).resolve(),
            model=os.environ.get("CODEX_GATEWAY_MODEL", "gpt-5.6-terra"),
            host=host,
        )
