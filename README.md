# codex-done-notify (WSL -> Windows 11)

Plays a Windows sound and shows a Windows toast when Codex finishes a turn.

## Install
Symlink into Codex config location:
ln -sf ~/repos/codex-done-notify/notify_windows.py ~/.codex/notify_windows.py

Add to ~/.codex/config.toml:
notify = ["python3", "/home/sarav/.codex/notify_windows.py"]

## Test
python3 ~/.codex/notify_windows.py '{"type":"agent-turn-complete","last-assistant-message":"Test"}'
