"""a-train: merges labelled pull requests one at a time, first labelled first.

Every run reads the labels from GitHub, works out whose turn it is and does
the next step. Nothing is stored between runs, so a run that is skipped,
repeated or cut short does no harm: the next one picks up from what it finds.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime, tzinfo
from zoneinfo import ZoneInfo

MERGE = "merge"
NEXT = "merge next"
BOARD_LABEL = "a-train"
BOARD_TITLE = "Merge queue"
FAILED = {
    "ACTION_REQUIRED",
    "CANCELLED",
    "ERROR",
    "FAILURE",
    "STALE",
    "STARTUP_FAILURE",
    "TIMED_OUT",
}


@dataclass(frozen=True)
class Label:
    """A merge label on a PR: when it was last added, and by whom."""

    at: datetime
    by: str


@dataclass
class PullRequest:
    number: int
    title: str
    id: str = ""
    head: str = ""
    base: str = "main"
    draft: bool = False
    fork: bool = False
    review: str | None = None  # GitHub's reviewDecision
    labels: dict[str, Label] = field(default_factory=dict)  # merge labels only
    auto_merge_by: str | None = None
    auto_merge_at: datetime | None = None

    @property
    def label(self) -> Label:
        return self.labels.get(NEXT) or self.labels[MERGE]


@dataclass(frozen=True)
class Check:
    name: str
    result: str  # a conclusion in capitals, or PENDING
    required: bool
    url: str = ""


@dataclass(frozen=True)
class Merged:
    number: int
    at: datetime


@dataclass
class State:
    me: str  # the login a-train acts as
    main: str  # the default branch
    open: list[PullRequest]
    merged: list[Merged]  # merged with a merge label, newest first


class Conflict(Exception):
    """GitHub can't merge main into the branch."""


class NothingToWaitFor(Exception):
    """Auto-merge was refused because the PR could merge right now."""


class CannotMerge(Exception):
    """The PR has to leave the line. The message says why, for its author."""


def line(prs: list[PullRequest], me: str) -> list[PullRequest]:
    """The labelled PRs in merge order: the one merging, then "merge next", then the rest."""

    def place(pr: PullRequest) -> tuple:
        return (pr.auto_merge_by != me, NEXT not in pr.labels, pr.label.at, pr.number)

    return sorted((pr for pr in prs if pr.labels), key=place)


class Train:
    def __init__(
        self, github, allowed: set[str] = frozenset(), zone: tzinfo = UTC, now=None
    ) -> None:
        self.github = github
        self.allowed = {login.lower() for login in allowed}
        self.zone = zone
        self.now = now or (lambda: datetime.now(UTC))

    def run(self) -> None:
        state = self.github.state()
        for pr in state.open:
            if pr.auto_merge_by == state.me and not pr.labels:
                self.github.disable_auto_merge(pr)  # its label was taken off
        waiting = []
        for pr in line(state.open, state.me):
            if self.allowed and pr.label.by.lower() not in self.allowed:
                names = ", ".join(sorted(self.allowed))
                self.drop(pr, state, f"{pr.label.by} added the label, and only {names} can.")
            else:
                waiting.append(pr)
        merging = None
        while waiting and merging is None:
            pr = waiting.pop(0)
            try:
                self.move(pr, state)
                merging = pr
            except CannotMerge as why:
                self.drop(pr, state, str(why))
        self.github.show_board(BOARD_TITLE, self.board(merging, waiting, state))

    def move(self, pr: PullRequest, state: State) -> None:
        """Take the PR at the front one step further, or say why it can't merge."""
        if pr.draft:
            raise CannotMerge("it is still a draft.")
        if pr.base != state.main:
            raise CannotMerge(f"it goes into `{pr.base}`, not `{state.main}`.")
        if pr.review in ("REVIEW_REQUIRED", "CHANGES_REQUESTED"):
            raise CannotMerge("it still needs an approving review.")
        if self.github.is_behind(pr, state.main):
            if pr.fork:
                raise CannotMerge(
                    f"it comes from a fork, which I can't update. Merge `{state.main}` "
                    "into its branch first."
                )
            try:
                pr.head = self.github.update(pr)
            except Conflict:
                raise CannotMerge(f"it has a conflict with `{state.main}`.") from None
        else:
            failed = [c for c in self.github.checks(pr) if c.required and c.result in FAILED]
            if failed:
                names = ", ".join(f"[{c.name}]({c.url})" if c.url else c.name for c in failed)
                raise CannotMerge(f"CI failed: {names}.")
        if pr.auto_merge_by == state.me:
            return
        try:
            self.github.enable_auto_merge(pr, self.commit_title(pr))
        except NothingToWaitFor:
            if not any(check.required for check in self.github.checks(pr)):
                raise CannotMerge(
                    f"`{state.main}` has no required checks, so nothing says it is safe."
                ) from None
            self.github.merge(pr, self.commit_title(pr))
        pr.auto_merge_by, pr.auto_merge_at = state.me, self.now()

    def drop(self, pr: PullRequest, state: State, why: str) -> None:
        if pr.auto_merge_by == state.me:
            self.github.disable_auto_merge(pr)
        for name in pr.labels:
            self.github.remove_label(pr, name)
        self.github.comment(
            pr, f"Taken out of the merge queue: {why}\n\nAdd the label again to rejoin."
        )

    @staticmethod
    def commit_title(pr: PullRequest) -> str:
        number = f"(#{pr.number})"
        return pr.title if pr.title.endswith(number) else f"{pr.title} {number}"

    def board(
        self, merging: PullRequest | None, waiting: list[PullRequest], state: State
    ) -> str:
        now = "nothing"
        if merging:
            now = f"#{merging.number}, since {self.when(merging.auto_merge_at)}"
        parts = [f"**Merging now:** {now}"]
        if waiting:
            parts.append("**Then**")
            parts.append(
                "\n".join(
                    f"{place}. #{pr.number}, labelled {self.when(pr.label.at)}"
                    + (f" (`{NEXT}`)" if NEXT in pr.labels else "")
                    for place, pr in enumerate(waiting, 1)
                )
            )
        if state.merged:
            parts.append("**Last merged**")
            parts.append(
                "\n".join(f"- #{pr.number}, {self.when(pr.at)}" for pr in state.merged[:5])
            )
        parts.append(
            f"<sub>To join, add the label `{MERGE}` to a pull request; `{NEXT}` goes ahead of "
            "the others. The labels decide the order: editing this issue changes nothing.</sub>"
        )
        return "\n\n".join(parts)

    def when(self, at: datetime) -> str:
        local = at.astimezone(self.zone)
        return f"{local.day} {local:%b, %H:%M}"


class GitHubError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"GitHub said {status}: {message}")
        self.status = status
        self.message = message


STATE = """
query($owner: String!, $name: String!, $labels: [String!]) {
  viewer { login }
  repository(owner: $owner, name: $name) {
    defaultBranchRef { name }
    pullRequests(states: OPEN, first: 100) { nodes {
      id number title isDraft isCrossRepository baseRefName headRefOid reviewDecision
      autoMergeRequest { enabledAt enabledBy { login } }
      labels(first: 50) { nodes { name } }
      timelineItems(itemTypes: [LABELED_EVENT], last: 100) { nodes {
        ... on LabeledEvent { createdAt label { name } actor { login } }
      } }
    } }
    merged: pullRequests(
      states: MERGED, first: 20, labels: $labels,
      orderBy: {field: UPDATED_AT, direction: DESC}
    ) { nodes { number mergedAt } }
  }
}"""

CHECKS = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    commits(last: 1) { nodes { commit { statusCheckRollup { contexts(first: 100) { nodes {
      ... on CheckRun {
        name status conclusion startedAt url: detailsUrl
        isRequired(pullRequestNumber: $number)
      }
      ... on StatusContext {
        name: context state startedAt: createdAt url: targetUrl
        isRequired(pullRequestNumber: $number)
      }
    } } } } } }
  } }
}"""


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text)


def login(actor: dict | None) -> str:
    """An app is `name[bot]` in some of GitHub's answers and `name` in others."""
    return (actor or {"login": "ghost"})["login"].removesuffix("[bot]")


class GitHub:
    """The few GitHub calls a-train makes."""

    def __init__(self, repo: str, token: str, api: str = "https://api.github.com") -> None:
        self.repo = repo
        self.owner, self.name = repo.split("/")
        self.token = token
        self.api = api

    def call(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(
            f"{self.api}/{path}",
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "a-train",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                text = answer.read()
        except urllib.error.HTTPError as error:
            text = error.read().decode(errors="replace")
            try:
                message = json.loads(text).get("message", text)
            except ValueError:
                message = text
            raise GitHubError(error.code, message) from None
        return json.loads(text) if text else None

    def write(self, method: str, path: str, body: dict | None = None):
        """A call that changes something, so that a dry run can leave it out."""
        return self.call(method, path, body)

    def query(self, query: str, **variables) -> dict:
        answer = self.call("POST", "graphql", {"query": query, "variables": variables})
        if answer.get("errors"):
            raise GitHubError(200, "; ".join(e["message"] for e in answer["errors"]))
        return answer["data"]

    def mutate(self, name: str, **fields) -> None:
        kind = name[0].upper() + name[1:]
        self.query(
            f"mutation($input: {kind}Input!) "
            f"{{ {name}(input: $input) {{ clientMutationId }} }}",
            input=fields,
        )

    def state(self) -> State:
        data = self.query(STATE, owner=self.owner, name=self.name, labels=[MERGE, NEXT])
        repo = data["repository"]
        merged = [
            Merged(pr["number"], moment(pr["mergedAt"])) for pr in repo["merged"]["nodes"]
        ]
        return State(
            me=login(data["viewer"]),
            main=repo["defaultBranchRef"]["name"],
            open=[self.pull_request(node) for node in repo["pullRequests"]["nodes"]],
            merged=sorted(merged, key=lambda pr: pr.at, reverse=True),
        )

    @staticmethod
    def pull_request(node: dict) -> PullRequest:
        on = {label["name"] for label in node["labels"]["nodes"]} & {MERGE, NEXT}
        labels = {  # oldest first, so the last time a label was added wins
            event["label"]["name"]: Label(moment(event["createdAt"]), login(event["actor"]))
            for event in node["timelineItems"]["nodes"]
            if event["label"]["name"] in on
        }
        auto = node["autoMergeRequest"]
        return PullRequest(
            number=node["number"],
            title=node["title"],
            id=node["id"],
            head=node["headRefOid"],
            base=node["baseRefName"],
            draft=node["isDraft"],
            fork=node["isCrossRepository"],
            review=node["reviewDecision"],
            labels=labels,
            auto_merge_by=login(auto["enabledBy"]) if auto else None,
            auto_merge_at=moment(auto["enabledAt"]) if auto else None,
        )

    def is_behind(self, pr: PullRequest, main: str) -> bool:
        compared = self.call("GET", f"repos/{self.repo}/compare/{main}...{pr.head}?per_page=1")
        return compared["behind_by"] > 0

    def update(self, pr: PullRequest) -> str:
        """Merge main into the branch. GitHub does it a moment later: wait for it."""
        pull = f"repos/{self.repo}/pulls/{pr.number}"
        try:
            self.write("PUT", f"{pull}/update-branch", {"expected_head_sha": pr.head})
        except GitHubError as error:
            if error.status == 422 and "conflict" in error.message.lower():
                raise Conflict from None
            raise
        for _ in range(30):
            head = self.call("GET", pull)["head"]["sha"]
            if head != pr.head:
                return head
            time.sleep(1)
        raise GitHubError(504, f"#{pr.number} took in main, but its branch never changed")

    def checks(self, pr: PullRequest) -> list[Check]:
        data = self.query(CHECKS, owner=self.owner, name=self.name, number=pr.number)
        commit = data["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]
        found = (commit["statusCheckRollup"] or {"contexts": {"nodes": []}})["contexts"][
            "nodes"
        ]
        latest = {}  # a check that ran again counts by its last run
        for node in sorted(found, key=lambda node: node["startedAt"] or ""):
            result = node.get("conclusion") or node.get("state") or "PENDING"
            latest[node["name"]] = Check(
                node["name"], result, node["isRequired"], node["url"] or ""
            )
        return list(latest.values())

    def enable_auto_merge(self, pr: PullRequest, title: str) -> None:
        try:
            self.mutate(
                "enablePullRequestAutoMerge",
                pullRequestId=pr.id,
                mergeMethod="SQUASH",
                commitHeadline=title,
            )
        except GitHubError as error:
            if "clean status" in error.message or "unstable status" in error.message:
                raise NothingToWaitFor from None
            raise

    def disable_auto_merge(self, pr: PullRequest) -> None:
        self.mutate("disablePullRequestAutoMerge", pullRequestId=pr.id)

    def merge(self, pr: PullRequest, title: str) -> None:
        self.write(
            "PUT",
            f"repos/{self.repo}/pulls/{pr.number}/merge",
            {"merge_method": "squash", "commit_title": title, "sha": pr.head},
        )

    def remove_label(self, pr: PullRequest, name: str) -> None:
        quoted = urllib.request.quote(name, safe="")
        self.write("DELETE", f"repos/{self.repo}/issues/{pr.number}/labels/{quoted}")

    def comment(self, pr: PullRequest, text: str) -> None:
        self.write("POST", f"repos/{self.repo}/issues/{pr.number}/comments", {"body": text})

    def show_board(self, title: str, text: str) -> None:
        issues = f"repos/{self.repo}/issues"
        found = self.call(
            "GET", f"{issues}?labels={BOARD_LABEL}&state=open&sort=created&direction=asc"
        )
        boards = [issue for issue in found if "pull_request" not in issue]
        if boards:
            if (boards[0]["body"] or "") != text:
                self.write("PATCH", f"{issues}/{boards[0]['number']}", {"body": text})
            return
        made = self.write(
            "POST", issues, {"title": title, "body": text, "labels": [BOARD_LABEL]}
        )
        if made:
            try:
                self.mutate("pinIssue", issueId=made["node_id"])
            except GitHubError as error:  # a repo can pin only three
                print(f"Couldn't pin the board: {error.message}")


class DryRun(GitHub):
    """Reads GitHub for real and prints what it would change."""

    def write(self, method: str, path: str, body: dict | None = None) -> None:
        print(f"would {method} {path} {json.dumps(body, ensure_ascii=False) if body else ''}")

    def mutate(self, name: str, **fields) -> None:
        print(f"would {name} {json.dumps(fields, ensure_ascii=False)}")

    def update(self, pr: PullRequest) -> str:
        print(f"would update #{pr.number}")
        return pr.head


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    env = os.environ.get
    parser.add_argument("--repo", default=env("GITHUB_REPOSITORY"), help="owner/name")
    parser.add_argument(
        "--allow", default=env("A_TRAIN_ALLOW", ""), help="who may label: logins, by commas"
    )
    parser.add_argument("--timezone", default=env("A_TRAIN_TIMEZONE") or "UTC")
    parser.add_argument("--dry-run", action="store_true", help="only print the changes")
    args = parser.parse_args()
    token = env("GH_TOKEN")
    if not args.repo or not token:
        parser.error("needs --repo and a token in GH_TOKEN")
    kind = DryRun if args.dry_run else GitHub
    github = kind(args.repo, token, env("GITHUB_API_URL") or "https://api.github.com")
    allowed = {name.strip() for name in args.allow.split(",") if name.strip()}
    try:
        Train(github, allowed, ZoneInfo(args.timezone)).run()
    except GitHubError as error:
        print(f"a-train stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
