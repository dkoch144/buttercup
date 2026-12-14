"""CLI entry point for the local gateway."""

import logging

import uvicorn

from .openai_api import create_app
from .settings import Settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_environment()
    settings.workspace.mkdir(parents=True, exist_ok=True)
    uvicorn.run(create_app(settings), host=settings.host, port=8080)


if __name__ == "__main__":
    main()
