"""Screen understanding for Android: Native UI hierarchy nodes + Apple Vision OCR."""

import os
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

# Try importing macOS Vision & Quartz
_VISION_AVAILABLE = False
try:
    import Quartz
    import Vision
    from Foundation import NSURL
    _VISION_AVAILABLE = True
except ImportError:
    _VISION_AVAILABLE = False


def is_vision_available() -> bool:
    return _VISION_AVAILABLE


def parse_ui_hierarchy(xml_str: str) -> List[Dict[str, Any]]:
    """Parse UI Automator XML into list of UI elements.

    Each element has:
      text, desc, label, resource_id, class, package,
      clickable, checkable, checked, scrollable,
      bounds: [x1, y1, x2, y2],
      x: center_x, y: center_y,
      w: width, h: height,
      source: 'ui'
    """
    if not xml_str or not xml_str.strip():
        return []

    try:
        root = ET.fromstring(xml_str)
    except Exception:
        return []

    bounds_re = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
    elements: List[Dict[str, Any]] = []

    for elem in root.iter("node"):
        text = (elem.attrib.get("text") or "").strip()
        desc = (elem.attrib.get("content-desc") or "").strip()
        res_id = (elem.attrib.get("resource-id") or "").strip()
        cls = (elem.attrib.get("class") or "").strip()
        pkg = (elem.attrib.get("package") or "").strip()
        clickable = elem.attrib.get("clickable", "false").lower() == "true"
        checkable = elem.attrib.get("checkable", "false").lower() == "true"
        checked = elem.attrib.get("checked", "false").lower() == "true"
        scrollable = elem.attrib.get("scrollable", "false").lower() == "true"
        bounds_str = elem.attrib.get("bounds", "")

        m = bounds_re.match(bounds_str)
        if not m:
            continue

        x1, y1, x2, y2 = map(int, m.groups())
        w = max(0, x2 - x1)
        h = max(0, y2 - y1)
        if w == 0 or h == 0:
            continue

        cx = x1 + w // 2
        cy = y1 + h // 2
        label = text or desc

        # Skip invisible root containers with no label and not interactive
        if not label and not res_id and not clickable and not scrollable:
            continue

        elements.append({
            "label": label,
            "text": text,
            "desc": desc,
            "resource_id": res_id,
            "class": cls,
            "package": pkg,
            "clickable": clickable,
            "checkable": checkable,
            "checked": checked,
            "scrollable": scrollable,
            "bounds": [x1, y1, x2, y2],
            "x": cx,
            "y": cy,
            "w": w,
            "h": h,
            "source": "ui",
        })

    return elements


def image_size(png_path: str) -> Tuple[int, int]:
    """Get image dimensions in pixels."""
    if _VISION_AVAILABLE:
        src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(png_path), None)
        if src:
            props = Quartz.CGImageSourceCopyPropertiesAtIndex(src, 0, None)
            return int(props["PixelWidth"]), int(props["PixelHeight"])

    # Fallback to reading PNG IHDR header (bytes 16-24)
    with open(png_path, "rb") as f:
        data = f.read(24)
        if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
            w = int.from_bytes(data[16:20], byteorder="big")
            h = int.from_bytes(data[20:24], byteorder="big")
            return w, h
    return 720, 1612


def recognize_vision(png_path: str, min_confidence: float = 0.3) -> List[Dict[str, Any]]:
    """Recognize text in PNG via Apple Vision framework.

    Returns [{text, confidence, x, y, w, h, source: 'ocr'}]
    with center (x, y) in device screen pixels.
    """
    if not _VISION_AVAILABLE:
        return []

    if not os.path.exists(png_path) or os.path.getsize(png_path) == 0:
        return []

    img_w, img_h = image_size(png_path)
    if img_w == 0 or img_h == 0:
        return []

    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(
        NSURL.fileURLWithPath_(png_path), {}
    )
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)

    ok, err = handler.performRequests_error_([req], None)
    if not ok:
        raise RuntimeError(f"Vision OCR failed: {err}")

    results = []
    for obs in req.results() or []:
        cand = obs.topCandidates_(1)
        if not cand:
            continue
        conf = float(cand[0].confidence())
        if conf < min_confidence:
            continue

        bb = obs.boundingBox()
        # Vision uses normalized (0.0 to 1.0) with origin at bottom-left
        # Flip to top-left screen pixels:
        px = bb.origin.x * img_w
        py_top = (1.0 - bb.origin.y - bb.size.height) * img_h
        pw = bb.size.width * img_w
        ph = bb.size.height * img_h

        cx = round(px + pw / 2)
        cy = round(py_top + ph / 2)

        results.append({
            "text": str(cand[0].string()),
            "label": str(cand[0].string()),
            "confidence": round(conf, 3),
            "bounds": [int(px), int(py_top), int(px + pw), int(py_top + ph)],
            "x": cx,
            "y": cy,
            "w": round(pw),
            "h": round(ph),
            "source": "ocr",
        })

    return results
