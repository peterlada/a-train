Feature: Turns
  Whoever has the turn merges. The others wait without asking around.

  Scenario: Waiting when it is already your turn
    Given the line is 771, 774
    When android waits for PR 771
    Then the command succeeds at once

  Scenario: Waiting ends when the PR ahead is merged
    Given the line is 771, 774
    And site is waiting for PR 774
    When android marks PR 771 done
    Then site stops waiting, and the command succeeds
    And it is the turn of PR 774

  Scenario: Waiting ends when the PR ahead is dropped
    Given the line is 771, 774
    And site is waiting for PR 774
    When android drops PR 771 because "tests fail"
    Then site stops waiting, and the command succeeds

  Scenario: Waiting ends when your own PR is dropped
    Given the line is 771, 774
    And site is waiting for PR 774
    When ios drops PR 774 because "has a conflict"
    Then site stops waiting, and the command is refused
    And it says "has a conflict"

  Scenario: Waiting for a PR that never joined
    Given the line is 771
    When site waits for PR 774
    Then the command is refused
    And it says "a-train add 774"

  Scenario: Giving up after a while
    Given the line is 771, 774
    When site waits for PR 774 for at most 10 minutes
    And 10 minutes go by
    Then the command times out
    And it says "771 has the turn"
    And the line is 771, 774

  Scenario: Marking a PR done out of turn
    Given the line is 771, 774
    When site marks PR 774 done
    Then the command is refused
    And it says "771 has the turn"
    And the line is 771, 774

  Scenario: Dropping a PR needs a reason
    Given the line is 771, 774
    When ios drops PR 771 without a reason
    Then the command reports wrong usage
    And the line is 771, 774
