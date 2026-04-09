from __future__ import annotations

import importlib.util
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "slack_desktop_export.py"


def load_slack_export_module():
    spec = importlib.util.spec_from_file_location("slack_desktop_export", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def slack_export():
    return load_slack_export_module()


class FakeResponse(io.StringIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


def test_api_raises_on_non_ok_payload(monkeypatch, slack_export):
    session = slack_export.SlackSession(token="xoxc-test", desktop_cookie_value="xoxd-test")

    def fake_urlopen(_request):
        return FakeResponse(json.dumps({"ok": False, "error": "missing_scope"}))

    monkeypatch.setattr(slack_export.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Slack API conversations.history failed: missing_scope"):
        session.api("conversations.history")


def test_conversation_slug_sanitizes_path_characters(slack_export):
    assert slack_export.conversation_slug({"name": "../eng/core"}) == "eng_core"


def test_encrypted_cookie_hex_reports_locked_database(monkeypatch, slack_export):
    def fake_connect(*_args, **_kwargs):
        raise slack_export.sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(slack_export.sqlite3, "connect", fake_connect)

    with pytest.raises(RuntimeError, match="Quit Slack and retry if the database is locked"):
        slack_export.encrypted_cookie_hex("d")


def test_desktop_token_requires_leveldb_files(monkeypatch, tmp_path, slack_export):
    monkeypatch.setattr(slack_export, "LOCAL_STORAGE_DIR", tmp_path)

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("strings should not run when no LevelDB files exist")

    monkeypatch.setattr(slack_export.subprocess, "run", fail_if_called)

    with pytest.raises(RuntimeError, match=r"No \.ldb files found"):
        slack_export.desktop_token()


def test_export_conversations_uses_inclusive_start(monkeypatch, tmp_path, slack_export):
    calls = []

    class FakeSession:
        def api(self, method, params=None):
            calls.append((method, params))
            if method == "users.conversations":
                return {
                    "ok": True,
                    "channels": [{"id": "C123", "name": "../team/core"}],
                    "response_metadata": {},
                }
            if method == "conversations.history":
                return {"ok": True, "messages": [], "response_metadata": {}}
            raise AssertionError(f"Unexpected method: {method}")

    slack_export.export_conversations(
        session=FakeSession(),
        output_dir=tmp_path,
        start=datetime(2026, 4, 1, tzinfo=timezone.utc),
        end=datetime(2026, 4, 2, tzinfo=timezone.utc),
        types=slack_export.DEFAULT_TYPES,
    )

    history_params = next(params for method, params in calls if method == "conversations.history")
    assert history_params["inclusive"] == "true"
    assert (tmp_path / "team_core").is_dir()
