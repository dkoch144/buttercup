"""Small adapter around the locally authenticated Codex SDK."""

from collections.abc import Callable
from dataclasses import dataclass
import logging
from typing import Any


logger = logging.getLogger(__name__)


class CodexUnavailableError(RuntimeError):
    """The local Codex SDK is absent or the user has not authenticated it."""


@dataclass
class CodexResult:
    text: str
    thread_id: str | None = None


class CodexRunner:
    """Runs one bounded Codex turn using the local authenticated CLI session."""

    def __init__(self, model: str, workspace: str) -> None:
        self._model = model
        self._workspace = workspace

    async def run(
        self, prompt: str, thread_id: str | None = None, output_schema: dict[str, Any] | None = None
    ) -> CodexResult:
        try:
            from openai_codex import AsyncCodex, Sandbox
        except ImportError as error:  # pragma: no cover - exercised by installation, not unit tests
            raise CodexUnavailableError("Install openai-codex and authenticate with `codex login --device-auth`.") from error

        try:
            async with AsyncCodex() as codex:
                if thread_id:
                    thread = await codex.thread_resume(thread_id, cwd=self._workspace, sandbox=Sandbox.read_only)
                else:
                    thread = await codex.thread_start(
                        model=self._model,
                        sandbox=Sandbox.read_only,
                        cwd=self._workspace,
                    )
                result = await thread.run(prompt, output_schema=output_schema)
                return CodexResult(text=result.final_response, thread_id=thread.id)
        except Exception as error:  # SDK errors do not have a stable public hierarchy
            logger.exception("Codex turn failed")
            raise CodexUnavailableError(str(error)) from error


RunnerFactory = Callable[[], CodexRunner]
