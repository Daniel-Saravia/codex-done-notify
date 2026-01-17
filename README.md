# codex-done-notify (WSL -> Windows 11)

Plays a Windows sound and shows a Windows toast when Codex finishes a turn.
Runs from WSL and calls Windows PowerShell under the hood.

## How it works
- Codex invokes the script with a JSON payload (argv or stdin).
- The script filters for `agent-turn-complete`, trims the last assistant message, and logs to `~/.codex/notify_windows.log` by default.
- PowerShell plays the first `.mp3` in `sound/` (alphabetical; swap the file to change sounds), falls back to system sounds, and shows a toast with silent audio to avoid double playback.

## Requirements
- WSL on Windows 10/11.
- Windows PowerShell available at `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe` or on PATH (`powershell.exe` or `pwsh.exe`).
- Python 3.8+ in WSL.
- Codex configured to run a notify command.

## Install
1) Symlink into the Codex config location:
```bash
ln -sf "$HOME/repos/codex-done-notify/notify_windows.py" "$HOME/.codex/notify_windows.py"
```

2) Add to `~/.codex/config.toml`:
```toml
notify = ["python3", "/home/your-user/.codex/notify_windows.py"]
```
Replace `/home/your-user` with your WSL home path, or point directly to the repo script.

Default sound selection: drop a single `.mp3` into `sound/` (next to the script). If multiple exist, the first alphabetically is used. To switch sounds, replace that file.

To override the sound from config, add `--sound`:
```toml
notify = ["python3", "/home/your-user/.codex/notify_windows.py", "--sound", "ding.mp3"]
```
Place `ding.mp3` next to the script (relative paths resolve from the script directory), or use a full WSL/Windows path.

## Test
```bash
python3 "$HOME/.codex/notify_windows.py" '{"type":"agent-turn-complete","last-assistant-message":"Test"}'
```
Or via stdin:
```bash
echo '{"type":"agent-turn-complete","last-assistant-message":"Test"}' | python3 "$HOME/.codex/notify_windows.py"
```

## Configuration
- `CODEX_NOTIFY_TITLE`: override the toast title (default: `Codex: done`).
- `CODEX_NOTIFY_MAX_LEN`: max preview length (default: `220`).
- `CODEX_NOTIFY_SOUND`: path to a custom sound file (WSL path or Windows path like `C:\Windows\Media\notify.wav`).
  If it is a relative path, it resolves against the script directory first.
  When unset, the script uses the first `.mp3` in `sound/`, then falls back to `yourphone5.mp3` if present.
- `CODEX_NOTIFY_LOG`: log file path, or set to `0`/`off` to disable logging.
- `CODEX_POWERSHELL_EXE`: override the PowerShell executable (WSL path or `powershell.exe` on PATH).

## Development
```bash
python3 -m pip install -e .[dev]
python3 -m pytest
python3 -m ruff check .
```

## Troubleshooting
- No toast: ensure Windows notifications are enabled for "Windows PowerShell".
- No sound: confirm there is an `.mp3` in `sound/` (or update the path) and check system audio output.
- Verify triggers: open `~/.codex/notify_windows.log` for recent entries.
