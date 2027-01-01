"""How a-train reads GitHub's answers. GitHub itself is replaced by canned ones."""

from datetime import UTC, datetime

import pytest

import a_train
from a_train import Conflict, GitHub, GitHubError, Label, NothingToWaitFor, PullRequest


class Canned(GitHub):
    """Answers each call from a list, and remembers what was asked."""

    def __init__(self, *answers) -> None:
        super().__init__("someone/thing", "token")
        self.answers = list(answers)
        self.asked = []

    def call(self, method, path, body=None):
        self.asked.append((method, path, body))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(a_train.time, "sleep", lambda seconds: None)


PR = PullRequest(7, "Change", id="PR_7", head="old")


def node(**changes) -> dict:
    return {
        "id": "PR_7",
        "number": 7,
        "title": "Change",
        "isDraft": False,
        "isCrossRepository": False,
        "baseRefName": "main",
        "headRefOid": "old",
        "reviewDecision": None,
        "autoMergeRequest": None,
        "labels": {"nodes": []},
        "timelineItems": {"nodes": []},
    } | changes


def labelled(name: str, minute: int, by: str = "peterlada") -> dict:
    at = f"2027-01-01T14:{minute:02}:00Z"
    return {"label": {"name": name}, "createdAt": at, "actor": {"login": by}}


def test_a_label_counts_from_the_last_time_it_was_added():
    events = [labelled("merge", 1), labelled("site", 2), labelled("merge", 9, "someone")]
    pr = GitHub.pull_request(
        node(
            labels={"nodes": [{"name": "merge"}, {"name": "site"}]},
            timelineItems={"nodes": events},
        )
    )
    assert pr.labels == {"merge": Label(datetime(2027, 1, 1, 14, 9, tzinfo=UTC), "someone")}


def test_a_label_that_was_taken_off_does_not_count():
    pr = GitHub.pull_request(node(timelineItems={"nodes": [labelled("merge", 1)]}))
    assert pr.labels == {}


def test_an_app_has_one_name_whichever_way_github_writes_it():
    data = {
        "viewer": {"login": "my-train[bot]"},
        "repository": {
            "defaultBranchRef": {"name": "main"},
            "pullRequests": {
                "nodes": [
                    node(
                        autoMergeRequest={
                            "enabledAt": "2027-01-01T14:00:00Z",
                            "enabledBy": {"login": "my-train"},
                        }
                    )
                ]
            },
            "merged": {"nodes": []},
        },
    }
    state = Canned({"data": data}).state()
    assert state.open[0].auto_merge_by == state.me == "my-train"


def checks(*nodes) -> dict:
    commit = {"statusCheckRollup": {"contexts": {"nodes": list(nodes)}} if nodes else None}
    pull = {"commits": {"nodes": [{"commit": commit}]}}
    return {"data": {"repository": {"pullRequest": pull}}}


def check(conclusion, started, name="Test") -> dict:
    return {
        "name": name,
        "status": "COMPLETED" if conclusion else "IN_PROGRESS",
        "conclusion": conclusion,
        "startedAt": started,
        "url": None,
        "isRequired": True,
    }


def test_a_check_that_ran_again_counts_by_its_last_run():
    late, early = "2027-01-01T15:00:00Z", "2027-01-01T14:00:00Z"
    found = Canned(checks(check(None, late), check("FAILURE", early))).checks(PR)
    assert [(c.name, c.result) for c in found] == [("Test", "PENDING")]


def test_no_checks_yet():
    assert Canned(checks()).checks(PR) == []


def test_an_update_waits_for_the_new_commit():
    github = Canned({}, {"head": {"sha": "old"}}, {"head": {"sha": "new"}})
    assert github.update(PR) == "new"
    assert github.asked[0][2] == {"expected_head_sha": "old"}


def test_a_conflict_is_told_from_other_refusals():
    with pytest.raises(Conflict):
        Canned(GitHubError(422, "merge conflict between base and head")).update(PR)
    with pytest.raises(GitHubError, match="expected head"):
        Canned(GitHubError(422, "expected head sha didn't match")).update(PR)


def test_a_pr_that_can_merge_now_refuses_auto_merge():
    clean = {"errors": [{"message": "Pull request Pull request is in clean status"}]}
    with pytest.raises(NothingToWaitFor):
        Canned(clean).enable_auto_merge(PR, "Change (#7)")


def test_the_board_is_made_and_pinned_once():
    github = Canned([], {"node_id": "I_1"}, {"data": {}})
    github.show_board("Merge queue", "text")
    assert [method for method, *_ in github.asked] == ["GET", "POST", "POST"]
    assert github.asked[1][2]["labels"] == ["a-train"]
    assert github.asked[2][2]["variables"] == {"input": {"issueId": "I_1"}}


def test_the_board_is_only_written_when_it_changes():
    github = Canned([{"number": 3, "body": "text"}])
    github.show_board("Merge queue", "text")
    assert len(github.asked) == 1
    github = Canned([{"number": 3, "body": "older"}], {})
    github.show_board("Merge queue", "text")
    assert github.asked[1] == ("PATCH", "repos/someone/thing/issues/3", {"body": "text"})


def test_a_dry_run_changes_nothing(monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(GitHub, "call", lambda self, *call: asked.append(call) or [])
    github = a_train.DryRun("someone/thing", "token")
    github.comment(PR, "Hello")
    github.enable_auto_merge(PR, "Change (#7)")
    github.show_board("Merge queue", "text")
    assert [method for method, *_ in asked] == ["GET"]
    assert capsys.readouterr().out.count("would ") == 3
