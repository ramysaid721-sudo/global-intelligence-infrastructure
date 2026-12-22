# GPP Platform Adapters — Dry-Run Reference

## Purpose

The adapter layer translates a validated GPP publication plan into a platform-specific **publication intent**. The initial reference adapters target GitHub, GitLab, and Hugging Face.

## Security boundary

Version 1 adapters are deliberately dry-run only:

- no HTTP client or network access;
- no OAuth, personal access token, API key, or credential lookup;
- no repository, branch, file, pull request, release, model, dataset, or Space mutation;
- every returned intent states that execution did not occur;
- the caller must supply a structurally valid GPP plan for the exact target platform.

These adapters are translators, not authenticated platform clients and not proof that a remote operation would succeed.

## Python API

```python
from gii.publish_adapters import get_publication_adapter

adapter = get_publication_adapter("github")
intent = adapter.prepare(validated_gpp_plan)
print(intent.to_dict())
```

Supported platform identifiers: `github`, `gitlab`, and `huggingface`.

The common intent contains platform, operation, namespace, repository name, visibility, idempotency key, GPP plan ID, and a list of endpoint templates. Payloads are referenced by logical name rather than embedding private artifact contents.

## Platform notes

- **GitHub:** repository, branch, contents, pull-request, release, and project-update operation templates.
- **GitLab:** project, branch, commit, merge-request, release, and project-update operation templates. Project paths are URL-encoded.
- **Hugging Face:** repository, branch, commit, discussion/PR, and settings templates. A release operation is intentionally marked unsupported/manual-review because release semantics are not treated as equivalent to GitHub/GitLab releases.

Endpoint templates are descriptive planning data only. They are not executed and should be checked against the platform's current API documentation before a future authenticated adapter is implemented.

## Future authenticated adapter requirements

A real writer must be a separate implementation with:
1. authenticated actor identity bound to the GPP approval;
2. least-privilege, short-lived, platform-scoped credentials;
3. explicit repository and operation scopes;
4. durable idempotency and replay protection;
5. artifact digest verification immediately before upload;
6. a human approval bound to the exact plan digest and target;
7. remote-state verification and a signed publication receipt;
8. audit logging, rate-limit handling, and rollback/compensation policy;
9. tests against isolated sandbox repositories before production access.

No authenticated writer is included in this version.
