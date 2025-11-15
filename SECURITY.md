# Security Policy

We appreciate coordinated disclosure and want to keep the Axis One safe for everyone deploying it locally.

## Supported Versions

| Version | Supported |
| ------- | --------- |
| `main`  | ✅ Active development with security fixes |
| Latest tagged release | ✅ Receives fixes as patch releases when possible |
| Older releases | ❌ Please upgrade to the latest release |

We publish release notes in `ota.manifest` metadata and in the repository tags. Security fixes are highlighted so operators can prioritize updates.

## Reporting a Vulnerability

If you discover a vulnerability or suspect a security issue:

1. **Email `security@axis-one.local`.** Use an encrypted channel if possible and include steps to reproduce along with any logs or configuration snippets (scrub secrets first).
2. **Please do not open a public issue** until the fix is available. We will coordinate with you on timelines and attribution.
3. Expect an acknowledgment within 2 business days and a status update within 7 days.

## Update Process

- Critical fixes trigger a tagged release plus an OTA manifest update. Operators can run the OTA check from the admin dashboard or by calling the OTA endpoints.
- Non-critical fixes ship in the next scheduled release (typically monthly) and are noted in the changelog.
- When a vulnerability is resolved, we will credit reporters (unless you prefer anonymity) and describe required operator actions (e.g., updating `config.yaml`, rotating API keys).

Thank you for helping keep the appliance secure.
