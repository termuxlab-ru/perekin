# Perekin | Termux Lab

A small local file-sharing server for Python 3.9+ with no third-party dependencies. Upload and download files using a browser on devices connected to the same trusted Wi-Fi network.

**Latest release: [v0.1.4](https://github.com/termuxlab-ru/perekin/releases/tag/v0.1.4)** · [Download source ZIP](https://github.com/termuxlab-ru/perekin/archive/refs/tags/v0.1.4.zip). Experimental open-source project (MIT).

## Run on Android (Termux)

Install Termux from an official project source, then install Python (`pkg install python`). Download the official release ZIP and extract it into Termux's private home directory (not Android's shared Downloads directory). Open the extracted `perekin-0.1.4` directory before running the script. Run `python perekin.py` for local testing, or `python perekin.py --lan` to enable LAN access. Open the complete Wi-Fi/LAN secret URL printed by the server on another device on the same trusted network. The 127.0.0.1 URL only works on the host. Discovery prefers Wi-Fi/Ethernet interfaces rather than the VPN default route. If Android blocks discovery, find your host Wi-Fi IPv4 in Android settings, stop with Ctrl+C, and restart with `python perekin.py --lan --lan-ip 192.168.1.23` (replace the example IP with yours). Check VPN LAN access and router client isolation if the connection still fails. Stop with Ctrl+C.

Files persist in `shared/`; the secret URL changes on restart. Limits: 50 MiB per file, 250 MiB and 500 files in the shared folder. Existing names are not overwritten. Pending uploads reserve their name and quota; up to 8 simultaneous uploads and 32 connection handlers are allowed. Upload body and download transfer deadlines are 120 seconds, the per-I/O timeout is 30 seconds, and headers and TLS handshake have a 10-second limit. LAN binds to the selected IPv4. Use private Termux storage. Publication uses hard links or renameat2(RENAME_NOREPLACE), failing closed if neither is supported. A locked staging directory is cleaned on startup.

## Security and testing

SHA-256 is mandatory for uploads. The browser computes SHA-256 in 1 MiB slices before upload and checks the downloaded bytes against the server digest for files up to 50 MiB; compare the displayed hashes on both devices. SHA-256 detects corruption but is not authentication over HTTP. HTTP is unencrypted. Use only a trusted local network; never expose the port to the internet or share sensitive files. Anyone with the secret URL can upload and download. Run `python test_http.py`, `python test_concurrency.py`, `python test_lan.py`, and `node test_sha256.js` for regression checks. An optional Playwright browser test is included. Physical Android/Termux (Python 3.14) HTTP integration tests passed for v0.1.1; see [TESTING.md](TESTING.md) for current test evidence. The user reported successful two-phone operation both with VPN disabled and subsequently with VPN enabled in v0.1.3; universal VPN compatibility is not claimed. Independent physical-device SHA-256 values were not supplied; CI passed on all four Python versions and Chromium. See [Russian instructions](README.md) and [security notes](SECURITY.md).


## HTTPS (v0.1.4)

```sh
python perekin.py --lan --tls-cert /path/to/cert.pem --tls-key /path/to/key.pem
```

Use a trusted certificate with matching IP or hostname in SAN. Keep both credentials outside the shared folder and repository. Do not ignore certificate warnings. HTTP remains the default. Download verification hashes chunks but retains data for browser saving; total memory is not bounded to 1 MiB.

CI [#56](https://github.com/termuxlab-ru/perekin/actions/runs/53160704331) passed all five jobs, including a 50 MiB browser transfer with byte equality and SHA-256 verification. The user reported HTTP and HTTPS transfer between two phones on an intermediate v0.1.4 build. The final revision has not been tested on physical devices. No independent security audit has been performed.

All five checks on the [release commit](https://github.com/termuxlab-ru/perekin/commit/be3fb0d56c40cccb3008602a064025bd9e3ac0e1) passed. [CI #67](https://github.com/termuxlab-ru/perekin/actions/runs/53161317922) passed all five jobs, including trusted HTTPS upload/download and the shared download hashing/transfer deadline. The HTTPS regression requires the OpenSSL CLI (`pkg install openssl-tool` on Termux).
