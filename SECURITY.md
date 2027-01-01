# Security notes

This is a demonstration server, not a production or internet-facing service. It binds to loopback by default. LAN mode listens on all IPv4 interfaces; use it only on a trusted network. HTTP does not protect the URL or file contents against network interception. The URL grants both upload and download access. Use a dedicated private folder, never a folder containing secrets. Stop the server after use. Slow uploads can block other operations because the upload lock covers the request body; there is no global connection limit. Local processes with write access to the shared folder are outside the trust model. No independent security audit has been performed.

Please avoid sending sensitive data or publishing live secret URLs when reporting bugs.
