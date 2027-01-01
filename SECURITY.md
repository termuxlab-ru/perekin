# Security notes

Experimental local server; not for public internet exposure. Default binding is loopback; LAN binds to a selected IPv4, not an interface firewall. The secret URL grants both upload and download access. HTTP is unencrypted. Optional TLS 1.2+ requires a trusted certificate with matching SAN. Keep credentials outside the shared folder and repository; resolved paths inside the shared folder are rejected. Do not ignore certificate warnings.

Limits: 32 connection handlers, 8 concurrent uploads, 50 MiB per upload, 250 MiB and 500 files including reservations. Header deadline 10 seconds, TLS handshake timeout 10 seconds, per-I/O timeout 30 seconds, upload body and download transfer deadlines 120 seconds. Download hashing and body transmission share the same 120-second deadline; blocking filesystem operations are not independently interrupted. These limits reduce but do not eliminate denial-of-service risk.

SHA-256 is mandatory for uploads and verified on downloads in the browser; it is not authentication without trusted TLS. Upload hashing reads 1 MiB slices. Download verification streams the hash but retains chunks for browser saving; total browser memory can exceed file size. Local writers and filesystem races are outside the trust model. Use a dedicated private folder, never a folder containing secrets.

Publication uses hard links or renameat2(RENAME_NOREPLACE), failing closed if neither is supported. A locked staging directory is cleaned on startup; no empty destination placeholder is used. Atomic publication does not guarantee durability after power loss. Do not run multiple servers against the same folder or modify staging files manually.

CI #67 passed on four Python versions and Chromium, including trusted HTTPS transfer. This is not an independent security audit or proof of absence of vulnerabilities. Stop the server after use; never disclose live secret URLs.
