# Changelog

## 0.3.0

Use Heaven SDK 0.11 and its `/v2` API. A client you supply must come from that version. Without `seconds`, a sandbox runs until it is stopped or deleted. Commands return up to 8 MiB of output. A download of a missing file reports `file_not_found`, so an agent can start without its memory file.

## 0.2.1

Support Heaven SDK 0.6 and 0.7. The Deep Agents Code provider requires a nonblank `HEAVEN_API_KEY` and never falls back to a saved CLI login. Applications can still supply their own SDK client.

## 0.2.0

Use Heaven project sandboxes. Replace pool options with size and run duration, attach with a running SDK sandbox and use /work for project files.

## 0.1.0

Initial Heaven (heaven.dev) sandbox backend.
