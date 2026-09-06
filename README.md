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

## Setup photos

`assets/usb-c-phone-connection.png` and `assets/usb-c-cable-ends.png` are sanitized public copies. They illustrate connection only; they do not prove cable data capability or ADB authorization.
