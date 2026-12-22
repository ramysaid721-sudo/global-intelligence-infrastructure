# Capability Registry and Planner Contract (design baseline)

## Purpose and boundary

The registry is a discovery index for independently operated GII nodes. It helps
a planner find candidate capabilities; it is not an identity provider, trust
authority, consent service, scheduler, or execution engine.

A registry record is an untrusted pointer to a node manifest. A registry must
not convert a published capability claim into a verified capability. A planner
must preserve that distinction in every recommendation.

## Registry entry

A GIC registry entry contains:
- `gic_version`: the contract version.
- `node_id`: the node's declared identifier.
- `manifest_uri`: where the manifest can be retrieved.
- `manifest_digest`: SHA-256 digest of the exact manifest bytes, encoded as
  64 lowercase hexadecimal characters.
- `published_at` and `expires_at`: timezone-aware timestamps.
- `registry_entry_id`: unique identifier for this publication.
- `status`: `active` or `withdrawn`.

The digest detects content mismatch; it does not authenticate the publisher. Both Python and JavaScript reference implementations validate registry entries. Each now includes a process-local in-memory registry and a plan-only one-step planner; neither implementation authenticates publishers or persists records.
A registry implementation should retain publication history and tombstones,
apply expiry, rate limits, abuse controls, and privacy-preserving logs. Do not
publish private endpoints, personal memory, secrets, or sensitive capability
inputs.

## Discovery query

A query may filter by:
- capability ID and optional capability version;
- protocol ID and version;
- language/runtime (optional preference, never a hard requirement);
- data-class compatibility;
- geographic/data-residency constraints when explicitly required;
- availability freshness and registry status.

Results should expose the evidence basis for each field: self-declared,
registry-observed, independently tested, or externally attested. Do not collapse
these trust levels into one score. A ranking is a convenience signal, not
authorization or proof of quality.

## Planner output

A planner produces a proposed plan, not an executable command. Each step should
carry:
- stable `step_id` and `task_id`;
- target node and capability ID/version;
- dependency step IDs;
- structured input reference (avoid copying private data into the plan);
- required scopes and data class;
- consent requirement/reference (unverified until resolved by the authority);
- timeout/cost constraints;
- expected output/evidence requirements;
- rationale, uncertainty, and candidate alternatives.

The planner must preserve the original task ID and idempotency key when
replanning or retrying the same logical operation. A genuinely new operation
requires a new idempotency key. Transport adapters must not silently discard
these values.

## Safe planning sequence

1. Parse the user's goal and constraints.
2. Query the registry for candidate manifests.
3. Retrieve each manifest and verify its digest against the registry entry.
4. Validate GIC structure and record that validation is structural only.
5. Check capability/version, protocol, data-class, residency, and declared
   autonomy compatibility.
6. Produce a plan with explicit dependencies, uncertainty, scopes, and evidence
   requirements.
7. Resolve authenticated node identity and consent through a separate trusted
   authority before any execution.
8. Recompute effective autonomy as the minimum of node ceiling, owner policy,
   task grant, and platform policy.
9. Require human approval for high-impact or irreversible actions.
10. Record results, provenance, and evidence; do not equate a worker's success
    status with scientific or operational correctness.

## Failure and downgrade behavior

- Registry unavailable: return a discovery failure; do not invent candidates.
- Expired or withdrawn entry: exclude it from active candidates.
- Digest mismatch: reject the retrieved manifest and flag the record.
- Unknown major GIC version: reject or explicitly negotiate; never guess.
- Missing identity or consent authority: remain discovery/plan-only.
- Missing required scope: reject the candidate or request a new explicit grant;
  never broaden scopes automatically.
- Unsupported capability version: report incompatibility, not silent fallback.

## Implementation status

The discovery and planner rules above are the normative design contract. The Python and JavaScript reference packages implement process-local registries and plan-only one-step planners. Registration parses the exact UTF-8 JSON bytes whose SHA-256 digest is supplied, validates that parsed manifest, and stores that parsed object; it does not trust a separate caller-supplied capability object. The node exposes optional read-only registry search. The planner filters declared capability/version, protocol, scopes, data class, and expiry; it preserves task and idempotency identifiers and always returns `execution_authorized: false` with `consent_status: unverified`. There is still no hosted/authenticated registry, durable publication service, distributed query service, DAG scheduler, or remote execution network.
