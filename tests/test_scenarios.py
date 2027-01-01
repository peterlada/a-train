"""The scenarios in features/, run against the fake GitHub.

a-train runs after every event, as the workflow does, and again after each
merge until nothing changes.
"""

import re

import pytest
from fake_github import FakeGitHub
from pytest_bdd import given, parsers, scenarios, then, when

from a_train import Train, line

scenarios("../features")


def numbers(text: str) -> list[int]:
    return [int(number) for number in re.findall(r"\d+", text)]


class World:
    def __init__(self) -> None:
        self.github = FakeGitHub()
        self.allowed: set[str] = set()

    def event(self, act) -> None:
        self.github.tick()
        act()
        merges = -1
        while merges != len(self.github.merges):  # a merge is an event of its own
            merges = len(self.github.merges)
            Train(self.github, self.allowed, now=lambda: self.github.now).run()

    def label(self, prs: list[int], name: str, by: str) -> None:
        self.event(lambda: [self.github.label(number, name, by) for number in prs])

    def line(self) -> list[int]:
        queued = line(self.github.state().open, self.github.me)
        return [pr.number for pr in queued if not pr.auto_merge_by]

    def merging(self) -> list[int]:
        prs = self.github.state().open
        return [pr.number for pr in prs if pr.auto_merge_by == self.github.me]


@pytest.fixture
def world() -> World:
    return World()


PRS = r"(?P<prs>\d+(?:, \d+)*(?: and \d+)?)"


@given(parsers.re(rf"pull requests {PRS} are open and their CI passes$"))
def opened(world, prs):
    for number in numbers(prs):
        world.github.open(number)


@given(parsers.re(r"only (?P<login>\S+) may label$"))
def only(world, login):
    world.allowed = {login}


@given("anyone may label")
def anyone(world):
    world.allowed = set()


@given(parsers.re(rf"{PRS} (?:is|are) behind main$"))
def behind(world, prs):
    for number in numbers(prs):
        world.github.prs[number].behind = True


@given(parsers.parse("{number:d} is up to date with main"))
def up_to_date(world, number):
    world.github.prs[number].behind = False


@given(parsers.parse("CI is still running on {number:d}"))
def running(world, number):
    world.github.prs[number].checks = {"Test (1)": ("PENDING", True)}


@given(parsers.parse('{number:d} is titled "{title}"'))
def titled(world, number, title):
    world.github.prs[number].pr.title = title


@given(parsers.parse("{number:d} conflicts with main"))
def conflicts(world, number):
    world.github.prs[number].conflict = True


@given(parsers.parse("{number:d} is a draft"))
def draft(world, number):
    world.github.prs[number].pr.draft = True


@given(parsers.parse('{number:d} is a pull request into "{base}"'))
def into(world, number, base):
    world.github.prs[number].pr.base = base


@given(parsers.parse("{number:d} comes from a fork"))
def from_fork(world, number):
    world.github.prs[number].pr.fork = True


@given(parsers.parse("{number:d} needs a review"))
def needs_review(world, number):
    world.github.prs[number].pr.review = "REVIEW_REQUIRED"


@given("main has no required checks")
def no_required_checks(world):
    world.github.required_checks = False
    for remote in world.github.prs.values():
        remote.checks = {}


@given(parsers.parse("{who} turned on auto-merge on {number:d} by hand"))
def auto_merge_by_hand(world, who, number):
    world.github.prs[number].pr.auto_merge_by = who


LABELS = parsers.re(
    rf'(?P<who>\S+) (?:labels|labelled) {PRS} "(?P<name>[^"]+)"'
    r"(?P<how> in that order| at the same time)?$"
)


@given(LABELS)
@when(LABELS)
def labels(world, who, prs, name, how):
    if how == " at the same time":
        world.label(numbers(prs), name, who)
    else:
        for number in numbers(prs):
            world.label([number], name, who)


@when(parsers.parse('{who} takes "{name}" off {number:d}'))
def unlabels(world, who, name, number):
    world.event(lambda: world.github.prs[number].pr.labels.pop(name))


@when(parsers.parse("{who} closes {number:d}"))
def closes(world, who, number):
    world.event(lambda: setattr(world.github.prs[number], "status", "closed"))


@when(parsers.parse("{who} merges {number:d} by hand"))
def merges_by_hand(world, who, number):
    world.event(lambda: world.github.land(number, "by hand"))


@when(parsers.re(r"CI passes on (?P<number>\d+)$"))
def ci_passes(world, number):
    results = {"Test (1)": ("SUCCESS", True)}
    world.event(lambda: world.github.finish_ci(int(number), results))


@when(parsers.parse('CI fails on {number:d} in "{name}"'))
def ci_fails(world, number, name):
    world.event(lambda: world.github.finish_ci(number, {name: ("FAILURE", True)}))


@when(parsers.parse('CI passes on {number:d} but "{name}", which isn\'t required, fails'))
def ci_half_passes(world, number, name):
    results = {"Test (1)": ("SUCCESS", True), name: ("FAILURE", False)}
    world.event(lambda: world.github.finish_ci(number, results))


@when("someone empties the board")
def empties_board(world):
    world.github.boards[0]["text"] = ""


@then(parsers.re(r"(?P<number>\d+|nothing) is merging$"))
def is_merging(world, number):
    assert world.merging() == numbers(number)


@then(parsers.re(r"the line is (?P<prs>[\d, ]+)$"))
def line_is(world, prs):
    assert world.line() == numbers(prs)


@then(parsers.re(rf"{PRS} (?:is|are) merged(?: in that order)?$"))
def are_merged(world, prs):
    assert [number for number, *_ in world.github.merges] == numbers(prs)


@then(parsers.parse("{number:d} is not merged"))
def not_merged(world, number):
    assert world.github.prs[number].status != "merged"


@then(parsers.parse("{number:d} has no merge label"))
def no_label(world, number):
    assert world.github.prs[number].pr.labels == {}


@then(parsers.parse('the last comment on {number:d} says "{text}"'))
def last_comment(world, number, text):
    assert text in world.github.prs[number].comments[-1]
    assert len(world.github.prs[number].comments) == 1


@then(parsers.re(rf"{PRS} (?:was|were each) updated (?P<times>once|twice|0 times)$"))
def updated(world, prs, times):
    expected = {"0 times": 0, "once": 1, "twice": 2}[times]
    assert [world.github.prs[n].updates for n in numbers(prs)] == [expected] * len(numbers(prs))


@then(parsers.parse('the commit title is "{title}"'))
def commit_title(world, title):
    assert world.github.merges[-1][2] == title


@then(parsers.parse("auto-merge is still on for {number:d}"))
def still_auto(world, number):
    assert world.github.prs[number].pr.auto_merge_by


@then(parsers.parse('the board says "{text}"'))
def board_says(world, text):
    assert text in world.github.boards[0]["text"]


@then("there is 1 board, and it is pinned")
def one_board(world):
    assert [board["pinned"] for board in world.github.boards] == [True]
