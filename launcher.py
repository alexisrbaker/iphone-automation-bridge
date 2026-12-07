"""Best-effort startup for the companion apps used by the Match 3 player."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys


def settings_path():
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return local_app_data / "EnjoyMatch3" / "companions.json"


def save_companion_path(key, value):
    path = settings_path()
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        settings = {}
    settings[key] = str(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def _configured_path(key):
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8")).get(key)
    except (OSError, ValueError, AttributeError):
        value = None
    return Path(os.path.expandvars(value)) if value else None


def _existing_executable(variable, defaults):
    configured = os.environ.get(variable)
    setting_key = "icescreentouch" if variable == "ENJOY_ICESCREENTOUCH_EXE" else "airplay_receiver"
    saved = _configured_path(setting_key)
    candidates = ([saved] if saved else [])
    candidates.extend([Path(os.path.expandvars(configured))] if configured else [])
    candidates.extend(Path(os.path.expandvars(str(path))) for path in defaults)
    for path in candidates:
        if path.is_file():
            return path
    return None


def _process_running(image_names):
    if os.name != "nt":
        return False
    try:
        result = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return _tasklist_has_process(result.stdout, image_names)
    except (OSError, subprocess.SubprocessError, csv.Error):
        return False


def _tasklist_has_process(output, image_names):
    names = {row[0].casefold() for row in csv.reader(output.splitlines()) if row}
    return any(name.casefold() in names for name in image_names)


def _launch(path):
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(
        [str(path)], cwd=str(path.parent), stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        close_fds=True, creationflags=flags,
    )


def start_companions():
    """Open IceScreen Touch and 5KPlayer only when their processes are absent."""
    notes = []
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    program_files_x86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    app_dir = Path(sys.executable).resolve().parent

    ice_names = ("IceScreenTouch.exe",)
    if not _process_running(ice_names):
        ice_path = _existing_executable("ENJOY_ICESCREENTOUCH_EXE", (
            app_dir / "IceScreenTouch.exe",
            local_app_data / "Programs" / "IceScreenTouch" / "IceScreenTouch.exe",
            Path(r"E:\Downloads\windows-transport\IceScreenTouch.exe"),
        ))
        if ice_path:
            try:
                _launch(ice_path)
                notes.append("Opened IceScreen Touch")
            except OSError as exc:
                notes.append(f"Could not open IceScreen Touch: {exc}")
        else:
            notes.append("IceScreen Touch is not running; set ENJOY_ICESCREENTOUCH_EXE to its path")
    else:
        notes.append("IceScreen Touch is already running")

    receiver_names = ("Airplay.exe", "5KPlayer.exe")
    if not _process_running(receiver_names):
        receiver_path = _existing_executable("ENJOY_AIRPLAY_RECEIVER_EXE", (
            program_files_x86 / "DearMob" / "5KPlayer" / "5KPlayer.exe",
            program_files / "DearMob" / "5KPlayer" / "5KPlayer.exe",
            Path(r"C:\Program Files (x86)\DearMob\5KPlayer\5KPlayer.exe"),
        ))
        if receiver_path:
            try:
                _launch(receiver_path)
                notes.append("Opened the AirPlay receiver")
            except OSError as exc:
                notes.append(f"Could not open the AirPlay receiver: {exc}")
        else:
            notes.append("AirPlay receiver is not running; install or open one receiver")
    else:
        notes.append("AirPlay receiver is already running")
    return notes

