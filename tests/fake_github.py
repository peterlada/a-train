"""A GitHub with just enough behaviour to run a-train against."""

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from a_train import (
    Check,
    Conflict,
    Label,
    Merged,
    NothingToWaitFor,
    PullRequest,
    State,
)


@dataclass
class Remote:
    """A PR as GitHub knows it, with what a-train can't see directly."""

    pr: PullRequest
    behind: bool = False
    conflict: bool = False
    checks: dict[str, tuple[str, bool]] = field(default_factory=dict)
    updates: int = 0
    comments: list[str] = field(default_factory=list)
    status: str = "open"
    title: str = ""
    was_queued: bool = False


class FakeGitHub:
    me = "a-train"

    def __init__(self) -> None:
        self.now = datetime(2027, 1, 1, 14, 0, tzinfo=UTC)
        self.prs: dict[int, Remote] = {}
        self.merges: list[tuple[int, datetime, str]] = []
        self.boards: list[dict] = []
        self.required_checks = True

    def tick(self) -> None:
        self.now += timedelta(minutes=1)

    def open(self, number: int) -> None:
        pr = PullRequest(number, f"Change {number}", id=f"PR_{number}", head="head-0")
        self.prs[number] = Remote(pr, checks={"Test (1)": ("SUCCESS", True)})

    # What people and CI do

    def label(self, number: int, name: str, by: str) -> None:
        self.prs[number].pr.labels[name] = Label(self.now, by)
        self.prs[number].was_queued = True

    def finish_ci(self, number: int, results: dict[str, tuple[str, bool]]) -> None:
        self.prs[number].checks = results
        self.settle()

    def settle(self) -> None:
        """Auto-merge: GitHub merges what is allowed to merge."""
        for number, remote in self.prs.items():
            if remote.status == "open" and remote.pr.auto_merge_by and self.ready(remote):
                self.land(number, remote.title)

    def ready(self, remote: Remote) -> bool:
        needed = [result for result, required in remote.checks.values() if required]
        if self.required_checks and (not needed or remote.behind):
            return False
        return all(result == "SUCCESS" for result in needed)

    def land(self, number: int, title: str) -> None:
        self.prs[number].status = "merged"
        self.merges.append((number, self.now, title))
        for remote in self.prs.values():
            remote.behind = True

    # What a-train calls

    def state(self) -> State:
        return State(
            me=self.me,
            main="main",
            open=[deepcopy(r.pr) for r in self.prs.values() if r.status == "open"],
            merged=[
                Merged(number, at)
                for number, at, _ in reversed(self.merges)
                if self.prs[number].was_queued
            ],
        )

    def is_behind(self, pr: PullRequest, main: str) -> bool:
        return self.prs[pr.number].behind

    def update(self, pr: PullRequest) -> str:
        remote = self.prs[pr.number]
        if remote.conflict:
            raise Conflict
        remote.behind = False
        remote.updates += 1
        remote.checks = {"Test (1)": ("PENDING", True)} if self.required_checks else {}
        return f"head-{remote.updates}"

    def checks(self, pr: PullRequest) -> list[Check]:
        found = self.prs[pr.number].checks.items()
        return [Check(name, result, required) for name, (result, required) in found]

    def enable_auto_merge(self, pr: PullRequest, title: str) -> None:
        if self.ready(self.prs[pr.number]):
            raise NothingToWaitFor
        remote = self.prs[pr.number]
        remote.title = title
        remote.pr.auto_merge_by, remote.pr.auto_merge_at = self.me, self.now

    def disable_auto_merge(self, pr: PullRequest) -> None:
        remote = self.prs[pr.number]
        remote.pr.auto_merge_by = remote.pr.auto_merge_at = None

    def merge(self, pr: PullRequest, title: str) -> None:
        self.land(pr.number, title)

    def remove_label(self, pr: PullRequest, name: str) -> None:
        del self.prs[pr.number].pr.labels[name]

    def comment(self, pr: PullRequest, text: str) -> None:
        self.prs[pr.number].comments.append(text)

    def show_board(self, title: str, text: str) -> None:
        if not self.boards:
            self.boards.append({"title": title, "pinned": True})
        self.boards[0]["text"] = text
