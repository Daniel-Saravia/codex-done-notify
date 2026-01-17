#!/usr/bin/env python3
import base64
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Optional, Sequence, TextIO

DEFAULT_TITLE = "Codex: done"
DEFAULT_MESSAGE = "Turn complete"
DEFAULT_MAX_MESSAGE_LEN = 220
DEFAULT_LOG_PATH = "~/.codex/notify_windows.log"
DEFAULT_POWERSHELL_EXE = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
DEFAULT_POWERSHELL_TIMEOUT_SEC = 15
DISABLED_LOG_VALUES = {"", "0", "false", "off", "no"}


def ps_quote(value: str) -> str:
    # Escape for PowerShell single-quoted string literals.
    return value.replace("'", "''")


def is_windows_path(path: str) -> bool:
    return len(path) >= 3 and path[1] == ":" and path[2] in ("\\", "/")


def windows_path(path: str) -> str:
    if not path:
        return ""
    if is_windows_path(path):
        return path.replace("/", "\\")

    wslpath = shutil.which("wslpath")
    if wslpath:
        try:
            out = subprocess.check_output([wslpath, "-w", path], text=True).strip()
            if out:
                return out
        except Exception:
            pass

    absolute = os.path.abspath(path)
    if absolute.startswith("/mnt/") and len(absolute) >= 6:
        drive = absolute[5]
        if not drive.isalpha():
            return ""
        if len(absolute) == 6:
            return f"{drive.upper()}:\\"
        if len(absolute) > 6 and absolute[6] == "/":
            rest = absolute[7:].replace("/", "\\")
            return f"{drive.upper()}:\\{rest}" if rest else f"{drive.upper()}:\\"
    return ""


def parse_args(argv: Sequence[str]):
    sound_override = None
    if not argv:
        return [], sound_override

    remaining = [argv[0]]
    iterator = iter(argv[1:])
    for arg in iterator:
        if arg.startswith("--sound="):
            sound_override = arg.split("=", 1)[1]
            continue
        if arg == "--sound":
            try:
                sound_override = next(iterator)
            except StopIteration:
                sound_override = ""
            continue
        remaining.append(arg)
    return remaining, sound_override


def load_payload(argv: Sequence[str], stdin: TextIO) -> Optional[dict]:
    raw = None
    if len(argv) > 1 and argv[1]:
        raw = argv[1]
    elif not stdin.isatty():
        raw = stdin.read()
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def normalize_message(value: object, max_len: int) -> str:
    raw = "" if value is None else str(value)
    msg = " ".join(raw.split())
    if not msg:
        msg = DEFAULT_MESSAGE
    if max_len <= 0:
        return ""
    if len(msg) > max_len:
        if max_len <= 3:
            return msg[:max_len]
        return msg[: max_len - 3] + "..."
    return msg


def env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= 0 else default


def resolve_log_path() -> str:
    raw = os.getenv("CODEX_NOTIFY_LOG")
    if raw is None:
        raw = DEFAULT_LOG_PATH
    if raw.strip().lower() in DISABLED_LOG_VALUES:
        return ""
    return os.path.expanduser(raw)


def log_line(log_path: str, message: str) -> None:
    if not log_path:
        return
    try:
        log_dir = os.path.dirname(log_path)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as file:
            timestamp = datetime.now().isoformat(timespec="seconds")
            file.write(f"{timestamp} {message}\n")
    except Exception:
        pass


def resolve_sound_path(script_dir: str, override: Optional[str]) -> str:
    raw = override if override is not None else os.getenv("CODEX_NOTIFY_SOUND")
    if raw is None:
        sound_dir = os.path.join(script_dir, "sound")
        path = find_first_mp3(sound_dir)
        if not path:
            path = os.path.join(script_dir, "yourphone5.mp3")
            if not os.path.exists(path):
                return ""
    else:
        path = raw.strip()
        if not path:
            return ""
    if is_windows_path(path):
        return path.replace("/", "\\")
    path = os.path.expanduser(path)
    if os.path.isabs(path):
        return path if os.path.exists(path) else ""
    candidate = os.path.join(script_dir, path)
    if os.path.exists(candidate):
        return candidate
    return path if os.path.exists(path) else ""


def find_first_mp3(sound_dir: str) -> str:
    try:
        entries = sorted(
            name
            for name in os.listdir(sound_dir)
            if name.lower().endswith(".mp3")
            and os.path.isfile(os.path.join(sound_dir, name))
        )
    except OSError:
        return ""
    if not entries:
        return ""
    return os.path.join(sound_dir, entries[0])


def resolve_powershell_exe() -> str:
    env = os.getenv("CODEX_POWERSHELL_EXE")
    if env:
        env = env.strip()
        if env:
            if os.path.exists(env):
                return env
            resolved = shutil.which(env)
            if resolved:
                return resolved

    if os.path.exists(DEFAULT_POWERSHELL_EXE):
        return DEFAULT_POWERSHELL_EXE

    for name in ("powershell.exe", "pwsh.exe"):
        resolved = shutil.which(name)
        if resolved:
            return resolved
    return ""


def build_powershell_script(title: str, message: str, sound_path: str) -> str:
    title_q = ps_quote(title)
    msg_q = ps_quote(message)
    sound_q = ps_quote(sound_path)
    return f"""
$title = '{title_q}'
$msg   = '{msg_q}'
$soundPath = '{sound_q}'

# Play custom sound if available, otherwise fall back to system sound.
$played = $false
if ($soundPath -and (Test-Path $soundPath)) {{
  try {{
    Add-Type -AssemblyName PresentationCore | Out-Null
    $player = New-Object System.Windows.Media.MediaPlayer
    $player.Open([Uri]$soundPath)
    $player.Volume = 1.0
    $player.Play()

    $deadline = [DateTime]::UtcNow.AddMilliseconds(800)
    while (-not $player.NaturalDuration.HasTimeSpan -and [DateTime]::UtcNow -lt $deadline) {{
      Start-Sleep -Milliseconds 50
    }}

    if ($player.NaturalDuration.HasTimeSpan) {{
      $ms = [int][Math]::Min($player.NaturalDuration.TimeSpan.TotalMilliseconds, 8000)
      Start-Sleep -Milliseconds $ms
    }} else {{
      Start-Sleep -Milliseconds 2000
    }}
    $played = $true
  }} catch {{}}
}}
if (-not $played) {{
  try {{
    [System.Media.SystemSounds]::Asterisk.Play() | Out-Null
    $played = $true
  }} catch {{}}
}}

# Try toast
try {{
  [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
  [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null

  $titleEsc = [System.Security.SecurityElement]::Escape($title)
  $msgEsc   = [System.Security.SecurityElement]::Escape($msg)

  $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
  $xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$titleEsc</text><text>$msgEsc</text></binding></visual><audio silent='true'/></toast>")

  $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
  [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Windows PowerShell').Show($toast)
}} catch {{
  # Fallback beep
  if (-not $played) {{
    try {{ & "$env:WINDIR\\System32\\rundll32.exe" user32.dll,MessageBeep | Out-Null }} catch {{}}
  }}
}}
"""


def run_powershell(ps_script: str, exe: str, timeout_sec: int) -> bool:
    if not exe:
        return False
    encoded = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")
    try:
        subprocess.run(
            [
                exe,
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-STA",
                "-EncodedCommand",
                encoded,
            ],
            check=False,
            timeout=timeout_sec,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def main(argv: Optional[Sequence[str]] = None, stdin: Optional[TextIO] = None) -> int:
    argv = argv if argv is not None else sys.argv
    stdin = stdin if stdin is not None else sys.stdin

    parsed_argv, sound_override = parse_args(argv)
    payload = load_payload(parsed_argv, stdin)
    if not payload:
        return 0

    if payload.get("type") != "agent-turn-complete":
        return 0

    script_dir = os.path.dirname(os.path.realpath(__file__))
    title = os.getenv("CODEX_NOTIFY_TITLE", DEFAULT_TITLE)
    max_len = env_int("CODEX_NOTIFY_MAX_LEN", DEFAULT_MAX_MESSAGE_LEN)
    message = normalize_message(payload.get("last-assistant-message"), max_len)

    log_path = resolve_log_path()
    log_line(log_path, f"{payload.get('type')} {message}")

    sound_path = resolve_sound_path(script_dir, sound_override)
    sound_win = windows_path(sound_path) if sound_path else ""
    ps_script = build_powershell_script(title, message, sound_win)
    powershell_exe = resolve_powershell_exe()
    if not run_powershell(ps_script, powershell_exe, DEFAULT_POWERSHELL_TIMEOUT_SEC):
        log_line(log_path, "powershell_failed")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
