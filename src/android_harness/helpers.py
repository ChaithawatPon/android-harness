"""Core automation helpers for Android phone harness."""

import hashlib
import os
import shlex
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import adb
from .ocr import parse_ui_hierarchy, recognize_vision, is_vision_available

KEY_MAP = {
    "home": 3,
    "back": 4,
    "call": 5,
    "endcall": 6,
    "volume_up": 24,
    "volume_down": 25,
    "power": 26,
    "camera": 27,
    "clear": 28,
    "menu": 82,
    "enter": 66,
    "delete": 67,
    "tab": 61,
    "space": 62,
    "explorer": 64,
    "envelope": 65,
    "escape": 111,
    "forward_del": 112,
    "move_home": 122,
    "move_end": 123,
    "app_switch": 187,
    "recent": 187,
    "recent_apps": 187,
    "wake": 224,
    "sleep": 223,
}

COMMON_PACKAGES = {
    "line": "jp.naver.line.android",
    "facebook": "com.facebook.katana",
    "messenger": "com.facebook.orca",
    "instagram": "com.instagram.android",
    "x": "com.twitter.android",
    "twitter": "com.twitter.android",
    "tiktok": "com.ss.android.ugc.trill",
    "chrome": "com.android.chrome",
    "settings": "com.android.settings",
    "camera": "com.android.camera",
    "gallery": "com.coloros.gallery3d",
    "photos": "com.google.android.apps.photos",
    "playstore": "com.android.vending",
    "files": "com.google.android.documentsui",
    "youtube": "com.google.android.youtube",
    "maps": "com.google.android.apps.maps",
    "thaid": "th.go.dopa.bora.dims.ddopa",
    "tangrath": "th.or.dga.citizenportal",
    "grab": "com.grabtaxi.passenger",
    "lineman": "com.linecorp.linemanth",
    "lazada": "com.lazada.android",
    "shopee": "com.shopee.th",
}


# --- session / state ---

def connection_state() -> str:
    """Check connection status.

    Returns: 'ready' | 'no-device' | 'unauthorized' | 'offline' | 'multiple-devices' | 'adb-missing'
    """
    try:
        adb.get_adb_bin()
    except Exception:
        return "adb-missing"

    devices = adb.list_devices()
    if not devices:
        return "no-device"

    target_serial = os.environ.get("ANDROID_SERIAL")
    if target_serial:
        for d in devices:
            if d["serial"] == target_serial:
                return "ready" if d["state"] == "device" else d["state"]
        return "no-device"

    authorized = [d for d in devices if d["state"] == "device"]
    if not authorized:
        return devices[0]["state"]
    if len(authorized) > 1:
        return "multiple-devices"
    return "ready"


def ensure_device() -> Dict[str, str]:
    """Verify Android device is connected and authorized.

    If not ready, raises clear actionable instructions for the user.
    """
    state = connection_state()
    if state == "ready":
        return adb.get_target_device()
    if state == "adb-missing":
        raise RuntimeError("ADB not found. Please install Android platform tools: `brew install android-platform-tools`.")
    if state == "no-device":
        raise RuntimeError("No Android phone detected. Please connect phone via USB cable and unlock the screen.")
    if state == "unauthorized":
        raise RuntimeError(
            "Android phone is connected but unauthorized. Look at the phone screen and tap 'Always allow from this computer' / 'Allow USB debugging'."
        )
    if state == "multiple-devices":
        devices = adb.list_devices()
        serials = [d["serial"] for d in devices if d["state"] == "device"]
        raise RuntimeError(f"Multiple Android phones connected ({serials}). Please set ANDROID_SERIAL environment variable to select one.")
    raise RuntimeError(f"Android device connection state is '{state}'. Please check USB connection.")


def screen_info() -> Dict[str, Any]:
    """Return device metadata, screen dimensions, and frontmost app."""
    dev = ensure_device()
    w, h = adb.get_screen_size()
    focus = adb.get_current_focus()
    is_on = adb.is_screen_on()
    return {
        "serial": dev.get("serial", ""),
        "model": dev.get("model", ""),
        "product": dev.get("product", ""),
        "size": [w, h],
        "screen_on": is_on,
        "package": focus.get("package", ""),
        "activity": focus.get("activity", ""),
    }


def wake():
    """Turn screen on if asleep."""
    ensure_device()
    if not adb.is_screen_on():
        adb.run_shell("input keyevent 224")  # KEYCODE_WAKEUP
        time.sleep(0.3)


def unlock():
    """Wake and send unlock swipe/key."""
    ensure_device()
    adb.wake_and_unlock()


# --- reading screen ---

def screenshot(path: Optional[str] = None) -> str:
    """Capture device screen to PNG file.

    If path is None, saves to a unique temp file. Returns the absolute path.
    """
    ensure_device()
    if path is None:
        fd, path = tempfile.mkstemp(prefix="android_screen_", suffix=".png")
        os.close(fd)
    else:
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)

    png_bytes = adb.screencap_png()
    with open(path, "wb") as f:
        f.write(png_bytes)
    return path


def ui_nodes(filter_clickable: bool = False) -> List[Dict[str, Any]]:
    """Dump and parse native UI hierarchy elements.

    Returns: [{label, text, desc, resource_id, class, package, clickable, bounds, x, y, w, h}]
    """
    ensure_device()
    xml_str = adb.dump_ui_xml()
    elements = parse_ui_hierarchy(xml_str)
    if filter_clickable:
        return [e for e in elements if e.get("clickable")]
    return elements


def ocr(min_confidence: float = 0.3) -> List[Dict[str, Any]]:
    """Apple Vision OCR over screen capture.

    Returns: [{text, confidence, bounds, x, y, w, h, source: 'ocr'}]
    """
    ensure_device()
    tmp_path = screenshot()
    try:
        return recognize_vision(tmp_path, min_confidence=min_confidence)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def find_text(query: str, exact: bool = False, use_ocr: bool = True) -> List[Dict[str, Any]]:
    """Find elements matching query (case-insensitive substring or exact match).

    Searches UI hierarchy first, then Vision OCR if available.
    """
    ensure_device()
    q = query.lower().strip()
    hits = []

    # 1. Search UI hierarchy
    nodes = ui_nodes()
    for n in nodes:
        lbl = n.get("label", "").strip().lower()
        if exact:
            if lbl == q:
                hits.append(n)
        else:
            if q in lbl:
                hits.append(n)

    if hits:
        return hits

    # 2. Search Vision OCR if enabled
    if use_ocr and is_vision_available():
        ocr_boxes = ocr()
        for b in ocr_boxes:
            txt = b.get("text", "").strip().lower()
            if exact:
                if txt == q:
                    hits.append(b)
            else:
                if q in txt:
                    hits.append(b)

    return hits


def wait_stable(timeout: float = 5.0, interval: float = 0.5) -> bool:
    """Wait until screen contents stop changing (e.g. page finished loading/animating)."""
    ensure_device()
    deadline = time.time() + timeout
    prev_hash = None
    while time.time() < deadline:
        png_bytes = adb.screencap_png()
        cur_hash = hashlib.md5(png_bytes).hexdigest()
        if cur_hash == prev_hash:
            return True
        prev_hash = cur_hash
        time.sleep(interval)
    return False


# --- input & gestures ---

def tap(x: int, y: int):
    """Tap at screen coordinates (x, y)."""
    ensure_device()
    adb.run_shell(f"input tap {int(x)} {int(y)}")


def tap_element(elem: Dict[str, Any]):
    """Tap center of an element dictionary."""
    if "x" in elem and "y" in elem:
        tap(elem["x"], elem["y"])
    else:
        raise ValueError(f"Element has no coordinates: {elem}")


def tap_text(query: str, index: int = 0, exact: bool = False) -> Dict[str, Any]:
    """Find text on screen and tap its center.

    Raises RuntimeError with visible labels if text not found.
    """
    hits = find_text(query, exact=exact)
    if not hits:
        # Collect sample of visible labels for debugging
        all_nodes = ui_nodes()
        labels = [n["label"] for n in all_nodes if n.get("label")][:25]
        raise RuntimeError(f"No visible text matching {query!r}. Visible UI labels: {labels}")

    if index >= len(hits):
        raise IndexError(f"Found {len(hits)} matches for {query!r}, but index {index} was requested.")

    hit = hits[index]
    tap(hit["x"], hit["y"])
    return hit


def long_press(x: int, y: int, duration_ms: int = 1000):
    """Long press at (x, y)."""
    ensure_device()
    adb.run_shell(f"input swipe {int(x)} {int(y)} {int(x)} {int(y)} {int(duration_ms)}")


def swipe(direction: str, distance: float = 0.4, duration_ms: int = 250):
    """Swipe gesture in direction: 'up' | 'down' | 'left' | 'right'.

    Distance is fraction of screen dimension (default 0.4).
    """
    ensure_device()
    w, h = adb.get_screen_size()
    cx, cy = w // 2, h // 2
    dx = int({"left": -1, "right": 1}.get(direction, 0) * w * distance)
    dy = int({"up": -1, "down": 1}.get(direction, 0) * h * distance)

    if not dx and not dy:
        raise ValueError(f"Unknown direction {direction!r}. Use 'up', 'down', 'left', or 'right'.")

    x1, y1 = cx - dx // 2, cy - dy // 2
    x2, y2 = cx + dx // 2, cy + dy // 2
    adb.run_shell(f"input swipe {x1} {y1} {x2} {y2} {int(duration_ms)}")


def drag(x1: int, y1: int, x2: int, y2: int, duration_ms: int = 400):
    """Drag from (x1, y1) to (x2, y2)."""
    ensure_device()
    adb.run_shell(f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(duration_ms)}")


def scroll(direction: str = "down", amount: float = 0.4):
    """Scroll content.

    scroll('down') moves content down (swipes finger up).
    scroll('up') moves content up (swipes finger down).
    """
    swipe_dir = "up" if direction == "down" else "down"
    swipe(swipe_dir, distance=amount, duration_ms=300)


def scroll_screen(direction: str = "down", amount: float = 0.4, settle: float = 1.5) -> Dict[str, Any]:
    """Scroll one page and wait to settle.

    Returns {moved: bool, before: set, after: set, nodes: list}.
    """
    before_labels = frozenset(n["label"] for n in ui_nodes() if n.get("label"))
    scroll(direction, amount=amount)
    time.sleep(settle)
    after_nodes = ui_nodes()
    after_labels = frozenset(n["label"] for n in after_nodes if n.get("label"))

    overlap = len(before_labels & after_labels) / max(1, len(before_labels | after_labels))
    moved = overlap < 0.7
    return {
        "moved": moved,
        "overlap": round(overlap, 3),
        "before": before_labels,
        "after": after_labels,
        "nodes": after_nodes,
    }


def scroll_until(predicate: Callable[[List[Dict[str, Any]]], Any], direction: str = "down", amount: float = 0.4, max_scrolls: int = 30) -> Optional[Any]:
    """Scroll until predicate(nodes) returns a truthy value or list ends."""
    nodes = ui_nodes()
    hit = predicate(nodes)
    if hit:
        return hit

    stale_count = 0
    for _ in range(max_scrolls):
        res = scroll_screen(direction=direction, amount=amount)
        hit = predicate(res["nodes"])
        if hit:
            return hit
        if not res["moved"]:
            stale_count += 1
            if stale_count >= 2:
                return None
        else:
            stale_count = 0
    return None


def scroll_collect(extract: Optional[Callable[[List[Dict[str, Any]]], List[Any]]] = None, key: Optional[Callable[[Any], Any]] = None, direction: str = "down", max_scrolls: int = 50) -> Dict[str, Any]:
    """Scroll list from top to bottom collecting unique items."""
    seen_keys = set()
    collected = []

    for _ in range(max_scrolls):
        nodes = ui_nodes()
        items = extract(nodes) if extract else [n["label"] for n in nodes if n.get("label")]
        for it in items:
            k = key(it) if key else it
            if k not in seen_keys:
                seen_keys.add(k)
                collected.append(it)

        res = scroll_screen(direction=direction)
        if not res["moved"]:
            break

    return {"items": collected, "count": len(collected)}


def type_text(text: str):
    """Enter text into currently focused text field."""
    ensure_device()
    # Android's input command uses %s for spaces. Quote full argument before
    # remote-shell execution so typed text cannot turn into a shell command.
    escaped = text.replace(" ", "%s")
    try:
        escaped.encode("ascii")
        adb.run_shell(f"input text {shlex.quote(escaped)}")
    except UnicodeEncodeError:
        # Non-ASCII input needs a compatible on-device clipboard receiver.
        adb.run_shell(f"am broadcast -a clipper.set -e text {shlex.quote(text)}")


def press(key: str):
    """Press hardware / navigation key by name or keycode."""
    ensure_device()
    code = KEY_MAP.get(key.lower()) if isinstance(key, str) else key
    if code is None:
        raise ValueError(f"Unknown key {key!r}. Known keys: {list(KEY_MAP.keys())}")
    adb.run_shell(f"input keyevent {code}")


def home():
    """Press HOME key."""
    press("home")


def back():
    """Press BACK key."""
    press("back")


def app_switcher():
    """Press recent apps / app switch button."""
    press("recent")


# --- app management ---

def open_app(name_or_package: str):
    """Launch app by common name or exact package identifier."""
    ensure_device()
    pkg = COMMON_PACKAGES.get(name_or_package.lower(), name_or_package)

    # Launch app using monkey (resolves main launcher activity automatically)
    out = adb.run_shell(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1 2>/dev/null")
    if "No activities found" in out:
        raise RuntimeError(f"Could not launch {pkg!r}. Is the package installed?")
    time.sleep(0.5)


def force_stop(package: str):
    """Force stop an application."""
    ensure_device()
    adb.run_shell(f"am force-stop {package}")


def list_packages(third_party_only: bool = True) -> List[str]:
    """List installed package names."""
    ensure_device()
    flag = "-3" if third_party_only else ""
    out = adb.run_shell(f"pm list packages {flag}")
    pkgs = []
    for line in out.splitlines():
        if line.startswith("package:"):
            pkgs.append(line[len("package:"):].strip())
    return sorted(pkgs)


def current_app() -> Dict[str, str]:
    """Get current frontmost package and activity."""
    ensure_device()
    return adb.get_current_focus()


def shell(cmd: str) -> str:
    """Run raw adb shell command."""
    ensure_device()
    return adb.run_shell(cmd)
