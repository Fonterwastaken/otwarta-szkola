# Security policy — Skedio public synthetic preview

The public preview is a synthetic demonstrator, not an official school journal. It must not receive real pupil, guardian or staff data. Do not use the free hosting profile for school documentation. Only a reviewed, isolated, HTTPS preview may be exposed publicly; see docs/FINAL_RELEASE_CHECKLIST.md and docs/RELEASE_GATES.md.

## Reporting
Public GitHub issues are for non-security bugs and usability feedback reproduced on fictional data only. Do not post credentials, personal information, exploitable details, or screenshots containing real data. If GitHub private vulnerability reporting is enabled, use the repository's Security tab and Report a vulnerability. If it is unavailable, obtain a private contact from the maintainers before sending sensitive details. A verified private reporting channel and named incident owner are mandatory before public release; this file does not establish that either is configured.

## Incident handling
Restrict or stop affected preview access, preserve evidence without exposing personal data, revoke affected sessions and rotate compromised secrets. Record the incident, assess scope and restore a previously verified build. Tenant isolation, optional PostgreSQL RLS and automated security checks are not a substitute for independent review. Real-data use remains blocked until the operator, audit, data protection, recovery and legal gates are satisfied.
