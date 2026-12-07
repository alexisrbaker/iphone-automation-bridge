# iPhone Automation Bridge

Windows-compatible Python 3 command-line prototype for an existing WebDriverAgent (WDA) endpoint. It does not install WDA, provide Bluetooth control, or bypass signing. A compatible signed running WDA instance and USB port forwarding are prerequisites. Setup normally requires macOS/Xcode or a compatible prebuilt signed runner. This is not yet the license-free Bluetooth solution.

Upstream: https://github.com/appium/WebDriverAgent

With a trusted local WDA endpoint forwarded to localhost:8100:

```sh
python bridge.py status
python bridge.py session
python bridge.py screen screen.png
python bridge.py swipe 100 200 150 200
python bridge.py launch com.apple.Preferences
```

Coordinates are iOS logical points. Test on a harmless screen first. Some WDA versions require session-scoped routes. Do not expose WDA to the internet. No game solver is included. Physical device compatibility is untested.
