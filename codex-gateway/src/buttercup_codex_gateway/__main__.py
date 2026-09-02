"""CLI entry point for the local gateway."""

import uvicorn

from .openai_api import create_app
from .settings import Settings


def main() -> None:
    settings = Settings.from_environment()
    settings.workspace.mkdir(parents=True, exist_ok=True)
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8080)


if __name__ == "__main__":
    main()
