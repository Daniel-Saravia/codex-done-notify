#!/usr/bin/env python3
import base64
import json
import os
import subprocess
import sys
from datetime import datetime

def ps_quote(s: str) -> str:
    # Escape for PowerShell single-quoted string literals
    return s.replace("'", "''")

def run_powershell(ps_script: str) -> None:
    exe = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    encoded = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")
    subprocess.run(
        [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-STA", "-EncodedCommand", encoded],
        check=False,
    )

def main() -> int:
    if len(sys.argv) < 2:
        return 0

    try:
        payload = json.loads(sys.argv[1])
    except Exception:
        return 0

    if payload.get("type") != "agent-turn-complete":
        return 0

    title = "Codex: done"
    msg = (payload.get("last-assistant-message") or "Turn complete").strip()
    msg = " ".join(msg.split())
    if len(msg) > 220:
        msg = msg[:217] + "..."

    # Log so you can confirm Codex is triggering notify
    try:
        log_path = os.path.expanduser("~/.codex/notify_windows.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {payload.get('type')} {msg}\n")
    except Exception:
        pass

    title_q = ps_quote(title)
    msg_q = ps_quote(msg)

    ps = f"""
$title = '{title_q}'
$msg   = '{msg_q}'

# Always make noise (even if toast is blocked)
try {{ [System.Media.SystemSounds]::Asterisk.Play() | Out-Null }} catch {{}}

# Try toast
try {{
  [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
  [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null

  $titleEsc = [System.Security.SecurityElement]::Escape($title)
  $msgEsc   = [System.Security.SecurityElement]::Escape($msg)

  $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
  $xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$titleEsc</text><text>$msgEsc</text></binding></visual><audio src='ms-winsoundevent:Notification.Default'/></toast>")

  $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
  [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Windows PowerShell').Show($toast)
}} catch {{
  # Fallback beep
  try {{ & "$env:WINDIR\\System32\\rundll32.exe" user32.dll,MessageBeep | Out-Null }} catch {{}}
}}
"""
    run_powershell(ps)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
