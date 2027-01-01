Feature: Safe with many sessions
  Several sessions use the line at once, and any of them can crash.

  Scenario: Worktrees share one line
    Given a repo with two worktrees
    When PR 771 is added from the first worktree
    And PR 774 is added from the second worktree
    Then both worktrees show the line 771, 774

  Scenario: Separate repos have separate lines
    Given two separate repos
    When PR 771 is added in the first repo
    Then the line in the second repo is empty

  Scenario: Twenty PRs join at the same moment
    Given an empty line
    When 20 PRs are added at the same time
    Then all 20 are in line, each once
    And the log is numbered 1 to 20 with no gaps

  Scenario: A process killed while holding the lock blocks nobody
    Given the line is 771
    And a process was killed while holding the lock
    When site adds PR 774
    Then the line is 771, 774

  Scenario: A half-written last line is ignored and replaced
    Given the line is 771
    And the log ends in a half-written line
    When site adds PR 774
    Then the line is 771, 774
    And every line of the log is whole

  Scenario: Damage elsewhere stops everything
    Given the line is 771, 774, 776
    And line 2 of the log is damaged
    When android marks PR 771 done
    Then the command is refused
    And it says "line 2"
    And the log is unchanged

  Scenario: Outside a git repo
    Given a folder that is not in a git repo
    When someone shows the line
    Then the command is refused
    And it says "not in a git repo"

  Scenario: The git repo itself stays clean
    Given an empty line
    When android adds PR 771
    Then git status shows no changes
