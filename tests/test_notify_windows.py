import io
import json

import notify_windows


class FakeStdin(io.StringIO):
    def isatty(self) -> bool:
        return False


def test_load_payload_from_argv():
    payload = {"type": "agent-turn-complete", "last-assistant-message": "hi"}
    raw = json.dumps(payload)
    data = notify_windows.load_payload(["notify_windows.py", raw], FakeStdin(""))
    assert data == payload


def test_load_payload_from_stdin():
    payload = {"type": "agent-turn-complete"}
    raw = json.dumps(payload)
    data = notify_windows.load_payload(["notify_windows.py"], FakeStdin(raw))
    assert data == payload


def test_load_payload_invalid_json():
    data = notify_windows.load_payload(["notify_windows.py", "not-json"], FakeStdin(""))
    assert data is None


def test_normalize_message_default_and_trim():
    assert notify_windows.normalize_message("   hello   world   ", 220) == "hello world"
    assert notify_windows.normalize_message("", 220) == "Turn complete"


def test_normalize_message_length():
    msg = "x" * 230
    trimmed = notify_windows.normalize_message(msg, 220)
    assert len(trimmed) == 220
    assert trimmed.endswith("...")
    assert notify_windows.normalize_message("abcd", 3) == "abc"


def test_parse_args_sound_flag():
    raw = '{"type":"agent-turn-complete"}'
    args, sound = notify_windows.parse_args(
        ["notify_windows.py", "--sound", "ding.mp3", raw]
    )
    assert sound == "ding.mp3"
    assert args == ["notify_windows.py", raw]


def test_parse_args_sound_equals():
    raw = '{"type":"agent-turn-complete"}'
    args, sound = notify_windows.parse_args(
        ["notify_windows.py", "--sound=ding.mp3", raw]
    )
    assert sound == "ding.mp3"
    assert args == ["notify_windows.py", raw]


def test_resolve_sound_path_relative(tmp_path):
    script_dir = tmp_path / "script"
    script_dir.mkdir()
    sound = script_dir / "ding.mp3"
    sound.write_bytes(b"123")
    result = notify_windows.resolve_sound_path(str(script_dir), "ding.mp3")
    assert result == str(sound)


def test_resolve_sound_path_defaults_to_sound_dir(tmp_path):
    script_dir = tmp_path / "script"
    sound_dir = script_dir / "sound"
    sound_dir.mkdir(parents=True)
    first = sound_dir / "a.mp3"
    second = sound_dir / "b.mp3"
    first.write_bytes(b"1")
    second.write_bytes(b"2")
    result = notify_windows.resolve_sound_path(str(script_dir), None)
    assert result == str(first)


def test_resolve_sound_path_fallback_legacy(tmp_path):
    script_dir = tmp_path / "script"
    script_dir.mkdir()
    legacy = script_dir / "yourphone5.mp3"
    legacy.write_bytes(b"1")
    result = notify_windows.resolve_sound_path(str(script_dir), None)
    assert result == str(legacy)


def test_windows_path_fallback(monkeypatch):
    monkeypatch.setattr(notify_windows.shutil, "which", lambda _: None)
    monkeypatch.setattr(
        notify_windows.subprocess,
        "check_output",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("no wslpath")),
    )
    path = "/mnt/c/Users/test/file.mp3"
    assert notify_windows.windows_path(path) == "C:\\Users\\test\\file.mp3"
