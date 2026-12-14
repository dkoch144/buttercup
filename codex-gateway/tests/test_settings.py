import pytest

from buttercup_codex_gateway.settings import Settings


def test_gateway_defaults_to_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_GATEWAY_TOKEN", "test-token")
    monkeypatch.delenv("CODEX_GATEWAY_HOST", raising=False)
    assert Settings.from_environment().host == "127.0.0.1"


def test_gateway_accepts_a_private_interface(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_GATEWAY_TOKEN", "test-token")
    monkeypatch.setenv("CODEX_GATEWAY_HOST", "192.168.49.1")
    assert Settings.from_environment().host == "192.168.49.1"


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "8.8.8.8"])
def test_gateway_rejects_wildcard_and_public_addresses(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    monkeypatch.setenv("CODEX_GATEWAY_TOKEN", "test-token")
    monkeypatch.setenv("CODEX_GATEWAY_HOST", host)
    with pytest.raises(RuntimeError, match="loopback or private interface"):
        Settings.from_environment()
