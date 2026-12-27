# Security policy

## Supported versions

The latest release on the default branch receives security fixes during the alpha period.

## Reporting a vulnerability

Please do not publish credentials, exploit details, or sensitive traces in a public issue. Open a private security report through the repository's Security tab after publication. If private reporting is unavailable, contact the maintainers before opening a public issue.

Include the affected version, a minimal reproduction, impact, and any suggested mitigation. Remove secrets from all traces and attachments.

The alpha runner executes shell commands locally. Treat task files as code and run only files you trust until a sandbox backend is enabled.
