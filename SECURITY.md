# Security

This repository is an alpha reference implementation, not a production security boundary.

- Never commit secrets, credentials, private memory, or personal data.
- Treat model output, tool output, remote nodes, and contributed packages as untrusted.
- Use least privilege, explicit scoped consent, expiry, revocation, and audit trails.
- High-impact or irreversible actions require human approval.
- Report vulnerabilities privately to the repository maintainer; do not publish exploit details before a fix is available.
- Production use requires authenticated identities, cryptographic signatures, replay protection, encrypted durable storage, sandboxing, and independent security review.
