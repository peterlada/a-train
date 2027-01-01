Feature: The record
  The log says what was merged, in what order, and who changed the line.

  Scenario: The record shows merges in the order they happened
    Given the line is 771, 774
    When android marks PR 771 done as commit 2692676
    And site marks PR 774 done as commit be4f081
    And someone shows the log
    Then the log shows 774 merged as be4f081, then 771 merged as 2692676

  Scenario: The record keeps why a PR was dropped, and by whom
    Given the line is 771
    When ios drops PR 771 because "tests fail"
    And someone shows the log
    Then the log shows that ios dropped 771 because "tests fail"

  Scenario: A merge that already happened out of turn is still recorded
    Given the line is 771, 774
    When site marks PR 774 done anyway
    Then the line is 771
    And the log marks 774 as merged out of turn

  Scenario: A merged PR can't join again
    Given PR 771 is merged
    When android adds PR 771
    Then the command is refused
    And it says "771 is already merged"

  Scenario: Undoing a mistaken done
    Given PR 771 is merged
    When android adds PR 771 anyway
    Then the line is 771

  Scenario: Earlier entries never change
    Given the line is 771, 774
    And a copy of the log
    When android marks PR 771 done
    Then the log is the copy with one more line

  Scenario: The branch says who, when nobody else does
    Given a worktree on the branch "claude/ios/watch"
    When PR 780 is added from that worktree without a name
    Then the log says PR 780 was added by "claude/ios/watch"
