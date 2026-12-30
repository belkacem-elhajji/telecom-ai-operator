# Security and privacy

This repository is a single-user demonstration. Keep it on loopback and use fictional information. It has no user authentication, tenant isolation or production-grade identity checks. Knowing a phone number is enough to look up the demo customer. Do not expose the server through a tunnel, public proxy or shared network.

## Boundaries

- The combined launcher binds to 127.0.0.1, clears the two provider keys in its process and requires the SQLite demo. HTTP and WebSocket requests are checked for a local host and an allowed browser origin. Local programs can still make requests.
- Tool roles and input schemas are enforced in the application. They do not authenticate callers. The optional standalone MCP adapter must stay in a trusted process boundary.
- Audio handlers check allowed extensions and limit audio payloads to 8 MiB before decoding. The multipart parser can receive data before the application limit is applied. These limits do not bound decoded duration or replace network-level rate controls.
- Generated audio is served from the local speech cache. Uploads use temporary files with cleanup on normal completion and handled failures. Crashes can leave temporary files behind.
- The demo queue lives in process. Closing a tab or clearing the queue does not purge the database or call reports.

## Local data

Keep `artifacts/` private. It can contain SQLite files, conversation text, identifiers, reports, synthesized audio and diagnostic logs. Browser development tools may also display transcripts. The demo uses a fictional account. Never enter private customer information. When investigating a problem, reproduce it with synthetic inputs and share only redacted observations.

The checked-in recordings are synthetic. The video shows a local test account. The optional model weights and provider credentials are excluded from the repository. Never put secrets into frontend code or variables prefixed with `VITE_`.

## Review scope

Release checks covered the two Windows Python environments, the npm lockfile, browser origin restrictions, report paths, upload handling, provider isolation and fictional workflows. The dependency scans found no listed vulnerabilities in the final tested versions at scan time. Optional providers and the standalone MCP server were outside those scans. Recheck dependencies before release and after upgrades.

Report concerns privately to the maintainer. Leave credentials, real caller details, recordings and database exports out of public issues.

