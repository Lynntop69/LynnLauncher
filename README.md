# Lynn Launcher

Windows desktop launcher for the Lynn BeamMP community.

## Features
- Near-black interface with restrained blue accents.
- Server address is retrieved from the Lynn Panel API and is not embedded in this public repository or displayed in the interface.
- Connect button opens BeamMP Launcher and copies the server address for Direct Connect.
- Checks GitHub Releases for updates.
- Downloads and verifies the published installer, asks for confirmation, then launches the installer.

## Remote configuration

The launcher reads:

`https://lynnpanel.lynntop.site/api/launcher-config`

Expected response:

```json
{"server_address":"host.example:30814"}
```

The endpoint is public because the client needs the address to connect. The address is not a secret from a determined client or network observer.

## Build locally

1. Install Python 3.12 or newer.
2. Run `python -m pip install -r requirements.txt`.
3. Run `python LynnLauncher.py`.

## Release

Update `VERSION` in `LynnLauncher.py` and `MyAppVersion` in the workflow installer script to the same version.
Create and push a tag such as `v0.3.0`. GitHub Actions builds the EXE and Inno Setup installer, then publishes `LynnLauncher-Setup.exe` to the GitHub Release. The launcher uses that asset for in-app updates.
