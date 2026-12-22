"""Provider-neutral, dry-run publication adapters for GPP.

No network access, credentials, repository mutation, or platform API calls occur here.
Adapters translate an already validated GPP plan into reviewable operation intents.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

SUPPORTED_PLATFORMS = ("github", "gitlab", "huggingface")
SUPPORTED_OPERATIONS = (
    "create_repository", "create_branch", "commit_files",
    "open_pull_request", "create_release", "update_existing_project",
)


@dataclass(frozen=True)
class PublicationIntent:
    platform: str
    operation: str
    namespace: str
    repository_name: str
    visibility: str
    idempotency_key: str
    plan_id: str
    commands: tuple[dict[str, Any], ...]
    dry_run: bool = True
    network_accessed: bool = False
    credentials_used: bool = False
    external_side_effects_performed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "operation": self.operation,
            "namespace": self.namespace,
            "repository_name": self.repository_name,
            "visibility": self.visibility,
            "idempotency_key": self.idempotency_key,
            "plan_id": self.plan_id,
            "commands": [dict(command) for command in self.commands],
            "dry_run": self.dry_run,
            "network_accessed": self.network_accessed,
            "credentials_used": self.credentials_used,
            "external_side_effects_performed": self.external_side_effects_performed,
        }


class PublicationAdapter(Protocol):
    platform: str

    def prepare(self, plan: dict[str, Any]) -> PublicationIntent: ...


class DryRunAdapter:
    """Translate a validated plan into platform-specific, non-executable intents."""

    platform = "generic"

    def __init__(self, platform: str):
        if platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported publication platform")
        self.platform = platform

    def prepare(self, plan: dict[str, Any]) -> PublicationIntent:
        from .publication import validate_publication_plan

        errors = validate_publication_plan(plan)
        if errors:
            raise ValueError("invalid GPP publication plan: " + "; ".join(errors))
        if plan.get("platform") != self.platform:
            raise ValueError("plan platform does not match adapter")
        operation = plan["operation"]
        if operation not in SUPPORTED_OPERATIONS:
            raise ValueError("unsupported publication operation")

        target = f"{plan['namespace']}/{plan['repository_name']}"
        commands = self._commands(operation, target, plan)
        return PublicationIntent(
            platform=self.platform,
            operation=operation,
            namespace=plan["namespace"],
            repository_name=plan["repository_name"],
            visibility=plan["visibility"],
            idempotency_key=plan["idempotency_key"],
            plan_id=plan["plan_id"],
            commands=tuple(commands),
        )

    def _commands(self, operation: str, target: str, plan: dict[str, Any]) -> list[dict[str, Any]]:
        raise NotImplementedError


class GitHubDryRunAdapter(DryRunAdapter):
    platform = "github"

    def __init__(self):
        super().__init__("github")

    def _commands(self, operation: str, target: str, plan: dict[str, Any]) -> list[dict[str, Any]]:
        mapping = {
            "create_repository": ("POST", f"/user/repos"),
            "create_branch": ("POST", f"/repos/{target}/git/refs"),
            "commit_files": ("PUT", f"/repos/{target}/contents/{{path}}"),
            "open_pull_request": ("POST", f"/repos/{target}/pulls"),
            "create_release": ("POST", f"/repos/{target}/releases"),
            "update_existing_project": ("PATCH", f"/repos/{target}"),
        }
        method, endpoint = mapping[operation]
        return [{"method": method, "endpoint_template": endpoint,
                 "payload_reference": "reviewed_artifacts_and_plan",
                 "execution_status": "not_executed"}]


class GitLabDryRunAdapter(DryRunAdapter):
    platform = "gitlab"

    def __init__(self):
        super().__init__("gitlab")

    def _commands(self, operation: str, target: str, plan: dict[str, Any]) -> list[dict[str, Any]]:
        encoded = target.replace("/", "%2F")
        mapping = {
            "create_repository": ("POST", "/projects"),
            "create_branch": ("POST", f"/projects/{encoded}/repository/branches"),
            "commit_files": ("POST", f"/projects/{encoded}/repository/commits"),
            "open_pull_request": ("POST", f"/projects/{encoded}/merge_requests"),
            "create_release": ("POST", f"/projects/{encoded}/releases"),
            "update_existing_project": ("PUT", f"/projects/{encoded}"),
        }
        method, endpoint = mapping[operation]
        return [{"method": method, "endpoint_template": endpoint,
                 "payload_reference": "reviewed_artifacts_and_plan",
                 "execution_status": "not_executed"}]


class HuggingFaceDryRunAdapter(DryRunAdapter):
    platform = "huggingface"

    def __init__(self):
        super().__init__("huggingface")

    def _commands(self, operation: str, target: str, plan: dict[str, Any]) -> list[dict[str, Any]]:
        repo_type = plan.get("options", {}).get("repo_type", "model")
        if repo_type not in {"model", "dataset", "space"}:
            raise ValueError("Hugging Face repo_type must be model, dataset, or space")
        mapping = {
            "create_repository": ("POST", f"/api/repos/create"),
            "create_branch": ("POST", f"/api/repos/{repo_type}/{target}/branch/{'{branch}'}"),
            "commit_files": ("POST", f"/api/{repo_type}/{target}/commit/{'{revision}'}"),
            "open_pull_request": ("POST", f"/api/{repo_type}/{target}/discussions"),
            "create_release": ("UNSUPPORTED", "platform_release_semantics_require_review"),
            "update_existing_project": ("POST", f"/api/repos/{repo_type}/{target}/settings"),
        }
        method, endpoint = mapping[operation]
        return [{"method": method, "endpoint_template": endpoint,
                 "payload_reference": "reviewed_artifacts_and_plan",
                 "execution_status": "not_executed",
                 "manual_review_required": method == "UNSUPPORTED"}]


def get_publication_adapter(platform: str) -> PublicationAdapter:
    adapters = {
        "github": GitHubDryRunAdapter,
        "gitlab": GitLabDryRunAdapter,
        "huggingface": HuggingFaceDryRunAdapter,
    }
    try:
        return adapters[platform]()
    except KeyError as exc:
        raise ValueError("unsupported publication platform") from exc
