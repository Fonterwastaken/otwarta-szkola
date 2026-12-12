# Security policy (development)

Skedio v0.3 is a synthetic demonstrator. Do not report real pupil records, credentials, or exploitable details in public issues. Before a public pilot the maintainers must configure a private vulnerability reporting channel and designate an incident owner. Do not use this software for official school documentation until formal approval and independent security review.

No demo-mode public deployment. No real data in test fixtures, CI logs, repository or screenshots. Tenant scoping is enforced in application projections and optional PostgreSQL RLS; it has not been independently audited. Treat database credentials as privileged. Rotate secrets and revoke sessions after an incident. Record incident timeline and preserve evidence under operator-approved procedures.
