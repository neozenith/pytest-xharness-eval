# Ticketing

This repository tracks work in GitHub Issues at `neozenith/pytest-xharness-eval`.
Run commands from the repository root.
All `gh` commands use the account selected here.

## Who Am I

Corroborate the Git author with the GitHub login before filtering or changing work.
The maintainer is Josh Peak, with GitHub login `neozenith`.
Either Git email, `neozenith.dev@gmail.com` or `joshpeak05@gmail.com`, is the maintainer.

```sh
git config user.name
git config user.email
GH_TOKEN="$(gh auth token --user neozenith)" gh api user --jq .login
```

Stop if these identities disagree.
Select the account per command, without switching the default login:

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue list --repo neozenith/pytest-xharness-eval
```

## Backlog

Assign every issue to `neozenith`.

| Category | Title prefix | Label |
|----------|--------------|-------|
| Bug | `[bug]` | `bug` |
| Feature | `[feat]` | `enhancement` |

Write the problem and acceptance criteria in a body file.
Create the issue with the matching prefix and label.

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue create --repo neozenith/pytest-xharness-eval --title "[feat] {title}" --label enhancement --assignee neozenith --body-file {body-file}
```

### Phases

GitHub milestones group issues into phases.
Give every new issue a milestone; ask when the phase is unclear.

| Milestone | Holds |
|-----------|-------|
| `Phase 1: Major refactor` | The report UI rewrite, the ADR migration, prose gates, documentation and examples |
| `Phase 2: Advanced enhancements` | Larger new capabilities, started after phase 1 closes |

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue edit {issue} --repo neozenith/pytest-xharness-eval --milestone "{milestone}"
```

## Deduplication

Search open and closed issues before creating one.
Broaden the search if the first keywords miss related work.

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue list --repo neozenith/pytest-xharness-eval --state all --search "{keywords} in:title,body" --json number,title,state,createdAt --limit 200
```

The earliest issue for the same work is canonical.
Report its URL instead of filing another issue.
Close existing later duplicates against it:

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue close {duplicate} --repo neozenith/pytest-xharness-eval --duplicate-of {canonical}
```

Keep one tracking comment on the canonical issue, with `Duplicates: N` followed by one issue link per bullet.
Create it on the first duplicate and edit that same comment thereafter.
Rewrite the canonical title and body when a duplicate adds useful requirements.
Preserve its scope and acceptance criteria.

Use a thumbs-up reaction for repeat demand.
Demand is the duplicate count plus total reactions.

Matching a closed issue does not reopen it automatically.
Ask whether the request is a regression or unfinished work.

## Relationships

Use GitHub's `blocked by` and `blocking` relationships to form an acyclic dependency graph.
Check transitive blockers before adding a link.
Ask about dependencies when creating an issue if they cannot be established from the request.

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue edit {issue} --repo neozenith/pytest-xharness-eval --add-blocked-by {blocker}
GH_TOKEN="$(gh auth token --user neozenith)" gh issue list --repo neozenith/pytest-xharness-eval --state all --json number,title,state,labels,milestone,parent,blockedBy,blocking,reactionGroups,comments --limit 200
```

An issue is ready when every blocker is closed and it belongs to the earliest open phase.
Retrieve missing linked issues and increase the limit if the listing reaches it.
Choose ready issues in dependency order.
Break ties by most open issues unblocked, bug before feature, highest demand, then lowest issue number.

### Pull request size

The limits are in [CONTRIBUTING.md](CONTRIBUTING.md#keep-each-pull-request-reviewable).
When a plan exceeds one, propose sub-issues under the issue, each small enough for one pull request, and ask once before filing them.
When a branch grows past one, ask once whether to split or continue.
Continuing is the maintainer's call for that branch.

File each sub-issue as [Backlog](#backlog) describes, adding its parent and blockers:

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue create --repo neozenith/pytest-xharness-eval --title "[feat] {title}" --label enhancement --assignee neozenith --body-file {body-file} --parent {parent} --blocked-by {blocker}
```

A parent closes when its last sub-issue closes.

## Where the Work Happens

The maintainer chooses.
An agent never picks worktrees on its own.

| The maintainer's request | Work happens |
|--------------------------|--------------|
| Says nothing about where | One issue at a time, in the current working directory |
| Says "one by one" or "one at a time" | One issue at a time, in the current working directory |
| Says "working dir" | In the current working directory |
| Says "worktree" or "worktrees" | In a git worktree per issue, beside the main checkout |

- **Worktrees suit small, well-scoped tasks:** several can run in parallel when each is easy to review.
- **The working directory suits complex or critical work:** one issue at a time keeps the maintainer steering.

## Works In Progress (WIP)

List open issues assigned to `neozenith`, draft and ready PRs authored by `neozenith`, local branches, and worktrees.
Group by feature branch without a PR, draft PR, and open PR.
List unmatched issues, branches, PRs, and worktrees separately.

```sh
GH_TOKEN="$(gh auth token --user neozenith)" gh issue list --repo neozenith/pytest-xharness-eval --assignee neozenith --state open --json number,title,url --limit 200
GH_TOKEN="$(gh auth token --user neozenith)" gh pr list --repo neozenith/pytest-xharness-eval --author neozenith --state open --json number,title,isDraft,headRefName,body,url --limit 200
git branch --list
git worktree list --porcelain
```

Use `XHE` as the issue key prefix and four descriptive words, kebab-cased in paths.

| Item | Bug | Feature |
|------|-----|---------|
| Branch | `fix/XHE-{number}-{description}` | `feat/XHE-{number}-{description}` |
| PR title | `[bug] XHE-{number} {description}` | `[feat] XHE-{number} {description}` |
| Worktree, when asked for | `../XHE-{number}-{description}` | `../XHE-{number}-{description}` |

The PR body contains `Closes #{number}`.
Base every branch on fresh `origin/main`.
Match older work through PR closing references, body links, and branch names without renaming it.
When no open PR or active development branch remains, report ready backlog issues in dependency order and what each unblocks.

### Decisions in a pull request

A pull request that makes a binding decision adds its record to [docs/adrs/](docs/adrs/README.md) as `proposed`.
Name each proposed record in the PR body, and ask the maintainer to read and accept or amend it before merge.
Once the maintainer accepts it, set its status and date, then mark and move any record it supersedes in the same pull request.

## Completed Work

Judge completion against freshly fetched `origin/main`.
Start every cleanup plan by updating local `main` to match it without discarding work.
Name dirty files or local commits that prevent the update.
Stop that step if a fast-forward is impossible.

| Trigger | Issue | Branches and worktrees |
|---------|-------|------------------------|
| PR merged | Close its related issue | Remove its local and remote branch and associated worktree |
| PR closed unmerged | Keep its related issue open | Remove its local and remote branch and associated worktree |
| Issue closed | Keep closed | Remove related branches and worktrees |

### Cleaning up after a merge

When the maintainer asks to merge a pull request and clean up, that request approves every row above for that pull request.
Do not ask again.
Report each item removed.

Pull requests are squash merged, so `git branch -d` always refuses the local branch.
Delete it with `git branch -D` when both of these hold:

- The pull request's state is `MERGED`.
- The local branch tip equals the pull request's `headRefOid`, so no local commit is lost.

Remove the worktree first, with `git worktree remove` and never `--force`.

### Any other cleanup

Present one section per trigger, with each affected item on its own line, and ask once before acting.
Stop and ask, even after a merge, when removal would lose uncommitted changes or unpushed commits.
Report refused removals and unmatched work left untouched.
