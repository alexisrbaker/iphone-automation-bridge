# iPhone Automation Bridge

Uses the upstream MIT-licensed [IceScreen Touch](https://github.com/shinplaster/IceScreenTouch) Bluetooth HID and AirPlay integration. No WebDriverAgent or Apple developer account. Requires Windows 10/11 x64, BLE peripheral support, Wi-Fi and a separate AirPlay receiver. Physical compatibility is not yet tested.

## First setup
Download the Windows build from this repository's Actions artifacts after a successful build. Extract it, run IceScreenTouch.exe and follow its Status checklist. Install an AirPlay receiver as described in the [upstream guide](https://github.com/shinplaster/IceScreenTouch/blob/main/docs/USER-GUIDE.md). On iPhone enable Settings > Accessibility > Zoom and pair as instructed by the app. Start Screen Mirroring. Test a harmless swipe. In Settings enable Automation API and save. Keep the token private. The upstream Python client verifies local process ownership.

For the optional command-line probe, install Python 3.10+ and install the upstream client from its clients/python directory using pip install . Then run python bridge.py status, python bridge.py screen, or python bridge.py swipe 0.5 0.8 0.5 0.2 on a harmless screen. Coordinates are normalized. No automatic game play yet.

The build is unsigned and includes no AirPlay receiver. Do not disable Windows security to run it. Upstream source is built without changes; its original name is retained for this private-use upstream build, not a rebranded product. See upstream license and trademark terms.
