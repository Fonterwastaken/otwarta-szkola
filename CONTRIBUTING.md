# Contributing to Skedio / Otwarta Szkoła

Use synthetic fixtures only. Do not upload student records, actual exports, secrets, credentials or backup files. Keep changes incremental and add regression tests for new behavior and authorization. Run `python release_check.py` locally; complete `python release_check.py --full` in CI with real dependencies before any engineering release. UI changes require native Chromium and mobile accessibility review; the DOM harness is supplemental. Report security issues through the private process in SECURITY.md, not a public issue with sensitive details.

The intended project model is free/open source; a final license still requires explicit rights-holder approval (EUPL-1.2 proposed). Do not assume that a public repository without a license grants permission to redistribute or modify. No real-school production deployment until legal, security and operator gates in STATUS.md are closed.
