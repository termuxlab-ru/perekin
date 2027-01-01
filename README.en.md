# Perekin | Termux Lab

A small local file-sharing server for Python 3.9+ with no third-party dependencies. Upload and download files using a browser on devices connected to the same trusted Wi-Fi network.

## Run on Android (Termux)

Install Termux from an official project source, then install Python (`pkg install python`). Extract the repository into Termux's private home directory. Run `python perekin.py` for local testing, or `python perekin.py --lan` to enable LAN access. Open the complete Wi-Fi/LAN secret URL printed by the server on another device on the same trusted network. The 127.0.0.1 URL only works on the host. Discovery prefers Wi-Fi/Ethernet interfaces rather than the VPN default route. If Android blocks discovery, find your host Wi-Fi IPv4 in Android settings, stop with Ctrl+C, and restart with `python perekin.py --lan --lan-ip 192.168.1.23` (replace the example IP with yours). Check VPN LAN access and router client isolation if the connection still fails. Stop with Ctrl+C.

Files persist in `shared/`; the secret URL changes on restart. Limits: 50 MiB per file, 250 MiB and 500 files in the shared folder. Existing names are not overwritten. Pending uploads reserve their name and quota; up to 8 simultaneous uploads and 32 connection handlers are allowed. A body-read deadline of 120 seconds and an idle timeout of 30 seconds limit slow uploads. Use private Termux storage. If hard links are unavailable, the server reserves the destination exclusively and atomically replaces its own reservation.

## Security and testing

The browser computes SHA-256 before upload and checks the downloaded bytes against the server digest for files up to 50 MiB; compare the displayed hashes on both devices. SHA-256 detects corruption but is not authentication over HTTP. HTTP is unencrypted. Use only a trusted local network; never expose the port to the internet or share sensitive files. Anyone with the secret URL can upload and download. Run `python test_http.py`, `python test_concurrency.py`, `python test_lan.py`, and `node test_sha256.js` for regression checks. An optional Playwright browser test is included. Physical Android/Termux (Python 3.14) HTTP integration tests passed for v0.1.1; see [TESTING.md](TESTING.md) for current test evidence. The user reported successful two-phone operation both with VPN disabled and subsequently with VPN enabled in v0.1.3; universal VPN compatibility is not claimed. Independent physical-device SHA-256 values were not supplied; CI passed on all four Python versions and Chromium. See [Russian instructions](README.md) and [security notes](SECURITY.md).

