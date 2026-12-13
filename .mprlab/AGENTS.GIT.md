# AGENTS.GIT.md

## Scope

Git and GitHub workflow guidance for this repository. Use this guide whenever branch, commit, pull request, release, or history operations are in scope.

## Rules

- Find the remote default branch and the open pull requests before you select a base or production branch.
- Discover the remote default branch before selecting a base or production branch.
- Use forward-only history. Do not rewrite, rebase, force-push, or amend published work.
- Branch names use taxonomy prefixes: `feature/`, `improvement/`, `bugfix/`, `maintenance/`, or `blocked/`.
- Keep one concrete issue or task per branch.
- Never create or use a separate Git worktree unless the user explicitly requests it in the current request.
- Work only in the existing primary checkout. If the checkout is not safe, stop and ask the user.
- Do not infer worktree permission from a request to isolate work or preserve unrelated changes.
- Do not infer permission from a request to branch, implement, commit, push, open a pull request, or parallelize.
- Prefer repo-native commands and documented release helpers.
- Do not commit secrets, local env files, generated caches, or ephemeral planning files.
- Run a deploy or publish command only when the user explicitly requests it and the repository contract permits it.

## Pull Requests

- If the repository has open pull requests, find the latest open pull request.
  Start the new branch from the head branch of that pull request.
  Set the same head branch as the target branch of the new pull request.
  Use this base and target also for work with no dependency on the latest open pull request.
- If the repository has no open pull requests, start the new branch from the remote default branch.
  Set the remote default branch as the target branch of the new pull request.
- Create each pull request as ready for review. Never create a draft pull request.

- Open pull requests after the applicable focused local checks pass. When a push or pull request starts full CI automatically, schedule that action at the selected final checkpoint. Honor a user instruction to skip CI before triggering a workflow.
- Use passing relevant tests as validation, whether they ran locally or in the pull request.
- Reuse passing results while the tested state remains unchanged.
- A pull request description must summarize changed behavior and completed validation.
- Keep release, publish, deploy, and production availability as separate statuses.

## Forbidden Operations

- `git push --force`
- `git rebase`
- `git reset --hard`
- history rewrites
- deleting or replacing user work without explicit instruction

## Validation

Before you finalize Git work, complete the applicable validation after the last change.
Use the policy's [Validation](POLICY.md#validation) rule to select the relevant tests.
Complete applicable independent reviews and selected CI gates before merge or completion.

Use that result while the applicable files stay the same.

Then, run these commands:

```bash
git diff --check
git status --short
```
