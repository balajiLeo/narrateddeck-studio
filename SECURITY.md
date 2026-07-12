# Security policy

## Reporting
Open a private security advisory on GitHub. Do not file public issues for exploitable problems.

## Design summary
Local-first: no deck, script, or voice data leaves the machine by default. Untrusted `.pptx` input is treated as hostile: ZIP-bomb limits (entry count, uncompressed size, compression ratio), path-traversal rejection, OLE/encryption detection before parsing, macro files rejected. No shell-string execution anywhere (FFmpeg/COM get argument arrays). API binds to 127.0.0.1 only. Credentials live exclusively in the OS credential store. Voice cloning requires explicit ownership consent and is fully deletable. Diagnostic bundles exclude recordings, scripts, deck contents, credentials, and PII unless the user opts in.

## Dependency policy
All dependencies pinned; Dependabot + `pip-audit`/`npm audit` in CI; GitHub secret scanning enabled for the repository.
