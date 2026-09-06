---
name: android-harness
description: Control a USB-connected Android phone with ADB. Read native UI, use OCR, tap, type, and test Android-only workflows. Also matches legacy spelling `andriod-harness`.
---

# Android Harness

Use for Android-only work such as mobile LINE workflows, device UI testing, or hardware checks. Prefer APIs or desktop browser work when phone is unnecessary.

## Setup

1. Connect unlocked Android phone with data-capable USB-C-to-USB-C cable.
2. Enable Developer options and USB debugging.
3. Approve phone USB-debugging RSA prompt.
4. Run `android-harness --doctor`.

Photos show physical setup only. They do not prove data transfer or ADB authorization. Never commit serials, screenshots, account data, or credentials.

## Use

```bash
android-harness <<'PY'
print(screen_info())
print(ui_nodes(filter_clickable=True))
PY
```

- Inspect with `ui_nodes()` first; use `ocr()` for missing accessibility text.
- Act with `tap_text()`, `tap()`, `type_text()`, `swipe()`, `home()`, and `back()`.
- Verify after every action with `wait_stable()` and a new screen read.
- For several devices, set `ANDROID_SERIAL` to intended serial.

## Safety

Ask before sending messages, buying, transferring money, or deleting data. Do not automate banking or bypass Android security.

`andriod-harness` remains a legacy command alias.
