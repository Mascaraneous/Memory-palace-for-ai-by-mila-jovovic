import os
import json
import tempfile
from mempalace.normalize import normalize


def test_plain_text():
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    f.write("Hello world\nSecond line\n")
    f.close()
    result = normalize(f.name)
    assert "Hello world" in result
    os.unlink(f.name)


def test_claude_json():
    data = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}]
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(data, f)
    f.close()
    result = normalize(f.name)
    assert "Hi" in result
    os.unlink(f.name)


def test_grok_json():
    """Normalizes Grok JSON exports into transcript format."""
    data = {
        "conversations": [
            {
                "conversation": {"title": "Test Conversation 1"},
                "responses": [
                    {"response": {"sender": "human", "message": "Hello, how are you?"}},
                    {"response": {"sender": "ASSISTANT", "message": "I'm doing great, thanks!"}},
                ],
            },
            {
                "conversation": {"title": "Test Conversation 2"},
                "responses": [
                    {"response": {"sender": "human", "message": "What's the weather?"}},
                    {"response": {"sender": "ASSISTANT", "message": "It's sunny today."}},
                ],
            },
        ]
    }
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    json.dump(data, f)
    f.close()
    result = normalize(f.name)
    assert "> Hello, how are you?" in result
    assert "I'm doing great, thanks!" in result
    assert "> What's the weather?" in result
    assert "It's sunny today." in result
    os.unlink(f.name)


def test_empty():
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    f.close()
    result = normalize(f.name)
    assert result.strip() == ""
    os.unlink(f.name)
