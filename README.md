# Lynn Launcher

A Windows desktop launcher for the Lynn BeamMP community.

## Features
- Minimal near-black interface with restrained blue accents.
- Server endpoint is not embedded in this public repository.
- Reads the server endpoint from the Lynn Panel remote configuration.
- Checks GitHub Releases for newer versions.

## Remote configuration

The launcher expects this endpoint:

`https://lynnpanel.lynntop.site/api/launcher-config`

It must return JSON in this format:

```json
{"server_address":"host.example:30814"}
```

The server address is deliberately not stored in this repository. It is still technically discoverable by a client that connects to the server (for example through network inspection); this design only keeps it out of public source code and the normal launcher interface.

## Build locally

1. Install Python 3.12 or newer.
2. Run `python -m pip install -r requirements.txt`.
3. Run `python LynnLauncher.py`.

## Release build

Tag a release such as `v0.2.0` and publish a Windows installer named `LynnLauncher-Setup.exe`. The GitHub Actions workflow builds a Windows executable and installer on tag pushes.
