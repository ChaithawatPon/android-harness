"""Low-level ADB bridge for Android device communication."""

import os
import re
import shutil
import subprocess
import time
from typing import Dict, List, Optional, Tuple

ADB_BIN: Optional[str] = None


def get_adb_bin() -> str:
    """Resolve adb executable path."""
    global ADB_BIN
    if ADB_BIN and os.path.exists(ADB_BIN):
        return ADB_BIN

    # Check environment variable
    if os.environ.get("ADB_PATH"):
        ADB_BIN = os.environ["ADB_PATH"]
        return ADB_BIN

    # Check standard paths
    which = shutil.which("adb")
    if which:
        ADB_BIN = which
        return ADB_BIN

    for candidate in [
        "/opt/homebrew/bin/adb",
        "/usr/local/bin/adb",
        os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
    ]:
        if os.path.exists(candidate):
            ADB_BIN = candidate
            return ADB_BIN

    raise RuntimeError("adb binary not found. Install adb (e.g. `brew install android-platform-tools`).")


def run_adb(args: List[str], serial: Optional[str] = None, timeout: float = 30.0, check: bool = True) -> subprocess.CompletedProcess:
    """Run adb command."""
    adb = get_adb_bin()
    target_serial = serial or os.environ.get("ANDROID_SERIAL")
    cmd = [adb]
    if target_serial:
        cmd.extend(["-s", target_serial])
    cmd.extend(args)

    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=check,
        )
        return res
    except subprocess.CalledProcessError as e:
        err_msg = e.stderr.strip() or e.stdout.strip()
        raise RuntimeError(f"ADB command failed ({' '.join(cmd)}): {err_msg}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"ADB command timed out after {timeout}s: {' '.join(cmd)}") from e


def run_shell(cmd_str: str, serial: Optional[str] = None, timeout: float = 30.0, check: bool = True) -> str:
    """Run adb shell command."""
    res = run_adb(["shell", cmd_str], serial=serial, timeout=timeout, check=check)
    return res.stdout.strip()


def exec_out(args: List[str], serial: Optional[str] = None, timeout: float = 30.0) -> bytes:
    """Run adb exec-out returning raw bytes."""
    adb = get_adb_bin()
    target_serial = serial or os.environ.get("ANDROID_SERIAL")
    cmd = [adb]
    if target_serial:
        cmd.extend(["-s", target_serial])
    cmd.extend(["exec-out"] + args)

    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=True,
        )
        return res.stdout
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"ADB exec-out failed ({' '.join(cmd)}): {err}") from e


def list_devices() -> List[Dict[str, str]]:
    """List connected adb devices with metadata."""
    try:
        res = run_adb(["devices", "-l"], check=False)
    except Exception:
        return []

    devices = []
    lines = res.stdout.strip().splitlines()
    for line in lines[1:]:  # skip 'List of devices attached'
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            serial = parts[0]
            state = parts[1]
            meta = {"serial": serial, "state": state}
            for token in parts[2:]:
                if ":" in token:
                    k, v = token.split(":", 1)
                    meta[k] = v
            devices.append(meta)
    return devices


def get_target_device(serial: Optional[str] = None) -> Dict[str, str]:
    """Return active target device or raise clear error."""
    devices = list_devices()
    if not devices:
        raise RuntimeError("No Android devices connected. Please connect your Android phone via USB and enable USB debugging.")

    target_serial = serial or os.environ.get("ANDROID_SERIAL")
    if target_serial:
        for d in devices:
            if d["serial"] == target_serial:
                if d["state"] == "unauthorized":
                    raise RuntimeError(f"Device {target_serial} is unauthorized. Please check phone screen and allow USB debugging prompt.")
                if d["state"] != "device":
                    raise RuntimeError(f"Device {target_serial} is in '{d['state']}' state.")
                return d
        raise RuntimeError(f"Target device {target_serial} not found in connected devices: {[d['serial'] for d in devices]}")

    # No specific serial requested
    authorized = [d for d in devices if d["state"] == "device"]
    if not authorized:
        first = devices[0]
        if first["state"] == "unauthorized":
            raise RuntimeError("Android device is connected but unauthorized. Look at phone screen and tap 'Allow USB debugging'.")
        raise RuntimeError(f"Connected Android device is in '{first['state']}' state.")

    if len(authorized) > 1:
        serials = [d["serial"] for d in authorized]
        raise RuntimeError(f"Multiple Android devices attached: {serials}. Set ANDROID_SERIAL environment variable to select one.")

    return authorized[0]


def get_screen_size(serial: Optional[str] = None) -> Tuple[int, int]:
    """Return physical screen size (width, height)."""
    out = run_shell("wm size", serial=serial)
    # Output: 'Physical size: 720x1612' or 'Override size: ...'
    m = re.search(r"(?:Override|Physical) size:\s*(\d+)x(\d+)", out)
    if m:
        return int(m.group(1)), int(m.group(2))
    return 720, 1612


def is_screen_on(serial: Optional[str] = None) -> bool:
    """Check if display is currently on."""
    try:
        out = run_shell("dumpsys power | grep -E 'mHoldingDisplaySuspendBlocker|mWakefulness='", serial=serial)
        if "mWakefulness=Awake" in out or "mHoldingDisplaySuspendBlocker=true" in out:
            return True
        out_disp = run_shell("dumpsys display | grep -E 'mScreenState|mDisplayState'", serial=serial)
        return "ON" in out_disp or "STATE_ON" in out_disp
    except Exception:
        return True


def get_current_focus(serial: Optional[str] = None) -> Dict[str, str]:
    """Get current focused window package and activity."""
    res = {"package": "", "activity": "", "raw": ""}
    try:
        out = run_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", serial=serial)
        res["raw"] = out
        m = re.search(r"([a-zA-Z0-9_\.]+)/([a-zA-Z0-9_\.]+)", out)
        if m:
            res["package"] = m.group(1)
            act = m.group(2)
            if act.startswith("."):
                act = res["package"] + act
            res["activity"] = act
    except Exception:
        pass
    return res


def wake_and_unlock(serial: Optional[str] = None):
    """Ensure screen is awake and unlocked."""
    if not is_screen_on(serial=serial):
        run_shell("input keyevent 224", serial=serial)  # KEYCODE_WAKEUP
        time.sleep(0.3)
    # Send menu/swipe up to dismiss lockscreen if simple swipe lock
    run_shell("input keyevent 82", serial=serial)  # KEYCODE_MENU
    time.sleep(0.2)


def screencap_png(serial: Optional[str] = None) -> bytes:
    """Capture screen as PNG bytes directly via exec-out."""
    return exec_out(["screencap", "-p"], serial=serial)


def dump_ui_xml(serial: Optional[str] = None) -> str:
    """Dump UI automator XML hierarchy."""
    tmp_remote = "/sdcard/window_dump.xml"
    run_shell(f"uiautomator dump {tmp_remote}", serial=serial)
    xml_data = exec_out(["cat", tmp_remote], serial=serial).decode("utf-8", errors="replace")
    return xml_data
