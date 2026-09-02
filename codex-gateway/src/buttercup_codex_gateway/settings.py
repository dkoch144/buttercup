"""Gateway configuration."""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Configuration read once when the gateway starts."""

    token: str
    database_path: Path
    workspace: Path
    model: str

    @classmethod
    def from_environment(cls) -> "Settings":
        token = os.environ.get("CODEX_GATEWAY_TOKEN", "")
        if not token:
            raise RuntimeError("CODEX_GATEWAY_TOKEN must be set before starting the gateway")
        return cls(
            token=token,
            database_path=Path(os.environ.get("CODEX_GATEWAY_DATABASE", ".codex-gateway.sqlite3")),
            workspace=Path(os.environ.get("CODEX_GATEWAY_WORKSPACE", "/tmp/buttercup-codex-gateway-workspace")).resolve(),
            model=os.environ.get("CODEX_GATEWAY_MODEL", "gpt-5.6-terra"),
        )
