import json
from pathlib import Path

from mempalace.normalize import normalize


def _write_text(tmp_path: Path, name: str, content: str) -> Path:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def _write_jsonl(tmp_path: Path, name: str, entries: list) -> tuple[Path, str]:
    lines = []
    for entry in entries:
        if isinstance(entry, str):
            lines.append(entry)
        else:
            lines.append(json.dumps(entry))

    content = "\n".join(lines) + "\n"
    path = _write_text(tmp_path, name, content)
    return path, content


def test_plain_text(tmp_path):
    path = _write_text(tmp_path, "notes.txt", "Hello world\nSecond line\n")
    result = normalize(str(path))
    assert "Hello world" in result


def test_claude_json(tmp_path):
    data = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}]
    path = tmp_path / "claude.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = normalize(str(path))
    assert "Hi" in result


def test_empty(tmp_path):
    path = _write_text(tmp_path, "empty.txt", "")
    result = normalize(str(path))
    assert result.strip() == ""


def test_codex_jsonl_normalizes_multi_turn_session(tmp_path):
    path, _ = _write_jsonl(
        tmp_path,
        "codex-session.jsonl",
        [
            {"type": "session_meta", "payload": {"id": "session-123"}},
            {"type": "response_item", "payload": {"type": "message", "text": "ignore me"}},
            {"type": "event_msg", "payload": {"type": "task_started"}},
            {"type": "event_msg", "payload": {"type": "user_message", "message": "What changed in phase 7?"}},
            {"type": "turn_context", "payload": {"cwd": "C:\\Code\\Alexandria"}},
            {"type": "event_msg", "payload": {"type": "agent_message", "message": "Phase 7 established the context mesh."}},
            {"type": "event_msg", "payload": {"type": "user_message", "message": "What comes next?"}},
            {"type": "event_msg", "payload": {"type": "agent_message", "message": "Phase 8 adds shared memory foundations."}},
        ],
    )

    result = normalize(str(path))

    assert (
        result
        == "> What changed in phase 7?\n"
        "Phase 7 established the context mesh.\n\n"
        "> What comes next?\n"
        "Phase 8 adds shared memory foundations.\n"
    )
    assert "response_item" not in result
    assert "task_started" not in result


def test_codex_jsonl_normalizes_incomplete_session_to_transcript(tmp_path):
    path, _ = _write_jsonl(
        tmp_path,
        "codex-incomplete.jsonl",
        [
            {"type": "session_meta", "payload": {"id": "session-456"}},
            {"type": "response_item", "payload": {"type": "message", "text": "ignore me"}},
            {"type": "event_msg", "payload": {"type": "task_started"}},
            {"type": "event_msg", "payload": {"type": "user_message", "message": "Use MemPalace first and answer in one sentence."}},
        ],
    )

    result = normalize(str(path))

    assert result == "> Use MemPalace first and answer in one sentence.\n"
    assert "session_meta" not in result


def test_codex_jsonl_requires_session_meta(tmp_path):
    path, raw_content = _write_jsonl(
        tmp_path,
        "codex-no-session-meta.jsonl",
        [
            {"type": "event_msg", "payload": {"type": "user_message", "message": "Hello"}},
            {"type": "event_msg", "payload": {"type": "agent_message", "message": "Hi there"}},
        ],
    )

    result = normalize(str(path))

    assert result == raw_content


def test_codex_jsonl_skips_malformed_lines_and_empty_messages(tmp_path):
    path, _ = _write_jsonl(
        tmp_path,
        "codex-noisy.jsonl",
        [
            {"type": "session_meta", "payload": {"id": "session-789"}},
            "this is not valid json",
            {"type": "event_msg", "payload": {"type": "user_message", "message": ""}},
            {"type": "event_msg", "payload": {"type": "user_message", "message": "Summarize the latest handoff."}},
            {"type": "event_msg", "payload": {"type": "agent_message", "message": "The latest handoff focused on shared memory."}},
        ],
    )

    result = normalize(str(path))

    assert result == "> Summarize the latest handoff.\nThe latest handoff focused on shared memory.\n"
