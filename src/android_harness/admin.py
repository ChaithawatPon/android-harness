"""Diagnostics: `android-harness --doctor` walks the ADB / device / permission ladder."""

import os
import tempfile
from . import adb
from .ocr import is_vision_available, parse_ui_hierarchy, recognize_vision


def _check(label: str, ok: bool, hint: str = "") -> bool:
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {label}" + (f" — {hint}" if not ok and hint else ""))
    return ok


def run_doctor() -> int:
    print("android-harness doctor\n")
    all_ok = True

    # 1. ADB binary
    adb_bin = None
    try:
        adb_bin = adb.get_adb_bin()
        all_ok &= _check(f"adb binary ({adb_bin})", True)
    except Exception as e:
        _check("adb binary", False, "Install adb via `brew install android-platform-tools`")
        return 1

    # 2. Devices attached
    devices = adb.list_devices()
    if not devices:
        _check("Android device connected", False, "Connect phone via USB and enable USB debugging")
        return 1

    _check(f"Android device attached ({len(devices)} found)", True)

    # 3. Authorization state
    target = None
    for d in devices:
        if d["state"] == "device":
            target = d
            break

    if not target:
        first = devices[0]
        hint = "Tap 'Allow USB debugging' on phone screen" if first["state"] == "unauthorized" else f"Device state is {first['state']}"
        _check(f"Device authorization ({first['serial']})", False, hint)
        return 1

    _check(f"Device authorized ({target['serial']}: {target.get('model', target.get('product', 'device'))})", True)

    # 4. Screen resolution & state
    try:
        w, h = adb.get_screen_size(serial=target["serial"])
        is_on = adb.is_screen_on(serial=target["serial"])
        _check(f"Screen size {w}x{h} (screen {'awake' if is_on else 'asleep'})", True)
    except Exception as e:
        all_ok &= _check("Query screen dimensions", False, str(e))

    # 5. Screen capture
    try:
        png = adb.screencap_png(serial=target["serial"])
        all_ok &= _check(f"Screen capture works ({len(png):,} bytes PNG)", len(png) > 10_000)
    except Exception as e:
        all_ok &= _check("Screen capture", False, str(e))

    # 6. UI Automator Dump
    try:
        xml_str = adb.dump_ui_xml(serial=target["serial"])
        nodes = parse_ui_hierarchy(xml_str)
        all_ok &= _check(f"UI hierarchy dump works ({len(nodes)} interactive/labeled elements)", len(nodes) > 0)
    except Exception as e:
        all_ok &= _check("UI hierarchy dump", False, str(e))

    # 7. Vision OCR
    if is_vision_available():
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png)
            tmp_path = f.name
        try:
            boxes = recognize_vision(tmp_path)
            _check(f"Apple Vision OCR works ({len(boxes)} text boxes)", True)
        except Exception as e:
            _check("Apple Vision OCR", False, str(e))
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    else:
        print("  [INFO] Apple Vision OCR not installed (using UI hierarchy element detection; install pyobjc-framework-Vision if full OCR needed)")

    print("\n" + ("all clear" if all_ok else "fix the FAILs above, then re-run"))
    return 0 if all_ok else 1
