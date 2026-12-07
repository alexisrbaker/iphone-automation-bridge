# iPhone Automation Bridge

The Enjoy Match 3 Windows app puts bot controls, phone preview, connection startup, and board recognition in one window. **Connect + Start** reuses or opens IceScreen Touch and 5KPlayer, waits for the iPhone screenshot, then starts the bot.

## One-time setup

Pair the iPhone with IceScreen Touch, enable the Automation API, and start Screen Mirroring once. The setup steps are in the upstream [IceScreen Touch guide](https://github.com/shinplaster/IceScreenTouch/blob/main/docs/USER-GUIDE.md) and [Automation API guide](https://github.com/shinplaster/IceScreenTouch/blob/main/docs/API.md).

IceScreen Touch provides Bluetooth input and the local Automation API, but it does not receive AirPlay video. A separate receiver is still required. 5KPlayer is detected by default; if either companion app is installed elsewhere, click **Set up connection apps** once and select its executable. Keep the phone mirrored while playing.

## Everyday use

1. Extract the latest `EnjoyMatch3-Windows` artifact from this repository's GitHub Actions.
2. Open `EnjoyMatch3.exe` and enable **Enable live controls** to allow moves.
3. Press **Connect + Start**. The app opens missing companion programs, waits up to 45 seconds for the Automation API and phone image, and starts play. The same window shows status and the live phone preview.

Leave live controls unchecked for preview-only mode. If connection setup is incomplete, the app reports that pairing, mirroring, or the Automation API still needs attention.

The build is unsigned and does not change Windows security settings. IceScreen Touch remains an upstream dependency. Its source is MIT licensed; the app name and icon remain theirs. See its [license](https://github.com/shinplaster/IceScreenTouch/blob/main/LICENSE) and [trademark notes](https://github.com/shinplaster/IceScreenTouch/blob/main/TRADEMARKS.md).
