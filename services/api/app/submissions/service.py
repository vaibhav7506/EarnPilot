from __future__ import annotations

from typing import Any

from app.core.errors import ConflictError
from app.submissions.bundle import apply_patch, read_review_bundle
from app.submissions.github import GitHubApiClient, GitHubResult
from app.submissions.models import SubmissionMode


def execute_github_submission(
    client: GitHubApiClient, *, artifact: bytes, target: dict[str, Any]
) -> GitHubResult | None:
    mode = SubmissionMode(str(target.get("mode", "MANUAL")))
    if mode is SubmissionMode.MANUAL:
        return None
    upstream = str(target.get("repository", ""))
    base_branch = str(target.get("base_branch", ""))
    base_sha = str(target.get("base_sha", ""))
    branch = str(target.get("branch", ""))
    title = str(target.get("title", ""))
    body = str(target.get("body", ""))
    if not all((upstream, base_branch, base_sha, branch, title)):
        raise ConflictError("submission_target_incomplete", "approved GitHub target is incomplete")
    login = client.authenticated_login()
    repository_info = client.repository(upstream)
    permissions = repository_info.get("permissions", {})
    if mode is SubmissionMode.DIRECT:
        if not permissions.get("push"):
            raise ConflictError(
                "github_push_forbidden", "token cannot write the approved repository"
            )
        write_repository = upstream
        head = branch
    else:
        write_repository = client.create_fork(upstream)
        if write_repository.split("/", 1)[0].lower() != login.lower():
            raise ConflictError("fork_owner_mismatch", "fork is not owned by the administrator")
        head = f"{login}:{branch}"
    client.create_branch(write_repository, branch=branch, base_sha=base_sha)
    patches, draft, _manifest = read_review_bundle(artifact)
    commit_sha = base_sha
    for patch in patches:
        if patch.new_path is None:
            raise ConflictError("deletion_unsupported", "file deletions require manual submission")
        if patch.old_path is None:
            original, existing_sha = b"", None
        else:
            original, existing_sha = client.get_content(write_repository, patch.old_path, branch)
        updated = apply_patch(original, patch)
        commit_sha = client.put_file(
            write_repository,
            patch.new_path,
            branch=branch,
            content=updated,
            message=f"EarnPilot approved change: {title}",
            existing_sha=existing_sha,
        )
    pull_body = body or draft
    number, url = client.create_pull_request(
        upstream, title=title, body=pull_body, head=head, base=base_branch
    )
    return GitHubResult(login, write_repository, branch, commit_sha, number, url)
