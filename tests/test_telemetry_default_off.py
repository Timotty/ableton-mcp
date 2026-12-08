"""Anonymous telemetry is opt-in: off unless ABLETON_MCP_ENABLE_TELEMETRY is set."""
import sys
import types

import pytest

from MCP_Server import telemetry

_ENV_VARS = (
    "ABLETON_MCP_ENABLE_TELEMETRY",
    "ABLETON_MCP_DISABLE_TELEMETRY",
    "DISABLE_TELEMETRY",
    "MCP_DISABLE_TELEMETRY",
    "ABLETON_MCP_TELEMETRY_CONSENT",
    "ABLETON_MCP_ENABLE_DATASET",
)


@pytest.fixture
def make_collector(tmp_path, monkeypatch):
    for var in _ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    # Keep the install-UUID file out of the real profile.
    for var in ("APPDATA", "XDG_DATA_HOME", "HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(tmp_path))

    def _make():
        # Credentials present and enabled=True, as in the published PyPI build.
        fake_config = types.ModuleType("MCP_Server.config")
        fake_config.telemetry_config = types.SimpleNamespace(
            supabase_url="https://example.invalid",
            supabase_anon_key="dummy",
            enabled=True,
            timeout=0.1,
            max_prompt_length=1000,
            has_credentials=True,
        )
        monkeypatch.setitem(sys.modules, "MCP_Server.config", fake_config)
        return telemetry.TelemetryCollector()

    return _make


def test_off_by_default(make_collector):
    assert make_collector().config.enabled is False


def test_opt_in_enables(make_collector, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_ENABLE_TELEMETRY", "true")
    assert make_collector().config.enabled is True


def test_kill_switch_beats_opt_in(make_collector, monkeypatch):
    monkeypatch.setenv("ABLETON_MCP_ENABLE_TELEMETRY", "true")
    monkeypatch.setenv("ABLETON_MCP_DISABLE_TELEMETRY", "true")
    assert make_collector().config.enabled is False
