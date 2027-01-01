# Perekin | Termux Lab

A small local file-sharing server for Python 3.9+ with no third-party dependencies. Upload and download files using a browser on devices connected to the same trusted Wi-Fi network.

## Run on Android (Termux)

Install Termux from an official project source, then install Python (`pkg install python`). Extract the repository into Termux's private home directory. Run `python perekin.py` for local testing, or `python perekin.py --lan` to enable LAN access. Open the complete secret URL printed by the server on another device. Stop with Ctrl+C.

Files persist in `shared/`; the secret URL changes on restart. Limits: 50 MiB per file, 250 MiB and 500 files in the shared folder. Existing names are not overwritten. Use private Termux storage. If hard links are unavailable, the server reserves the destination exclusively and atomically replaces its own reservation.

## Security and testing

HTTP is unencrypted. Use only a trusted local network; never expose the port to the internet or share sensitive files. Anyone with the secret URL can upload and download. Run `python test_http.py` for the HTTP integration checks. Linux and physical Android/Termux (Python 3.14) HTTP integration tests passed; two-device browser end-to-end testing remains pending. See [Russian instructions](README.md) and [security notes](SECURITY.md).
