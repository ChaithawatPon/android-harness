# Android Harness

Portable macOS command-line harness for a real Android phone over USB debugging. Native UI hierarchy is preferred; Apple Vision OCR is an optional fallback.

## Install

```bash
python3 -m pip install git+https://github.com/ChaithawatPon/android-harness.git
```

Install `adb` if needed:

```bash
brew install android-platform-tools
```

## Connect

1. Use data-capable USB-C-to-USB-C cable.
2. Unlock Android phone.
3. Enable Developer options and USB debugging.
4. Tap Allow on phone RSA debugging prompt.
5. Run `android-harness --doctor`.

`andriod-harness` is a legacy command alias.

## Example

```bash
android-harness <<'PY'
print(screen_info())
print(ui_nodes(filter_clickable=True))
PY
```

This controls real device. Get fresh user approval before sending messages, making purchases, transferring money, or deleting data.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

`tests/test_device_settings.py` is an example on-device suite against the stock Settings app (`com.android.settings`): open an app by package name, tap by text, OCR assert, screenshot. It skips when no authorized phone is attached.

## Setup photos

### 1. Host-to-Device Physical Connection
![USB-C Phone Connection](assets/usb-c-phone-connection.png)
*A physical USB-C to USB-C connection between the host laptop and an unlocked Android device placed on the desk.*

### 2. High-Quality Data Cable Ends
![USB-C Cable Ends](assets/usb-c-cable-ends.png)
*Close-up view of the reinforced braided USB-C cable connectors (straight and right-angled connectors) required for reliable data transfer and ADB communication.*

> **Privacy & Verification Note:** These photos illustrate physical hardware setup only. The screen remains off/black during photography to ensure zero personal data, serial numbers, or notification leaks. Physical connection alone does not prove data transfer capability or ADB authorization; always run `android-harness --doctor` to verify your session.
