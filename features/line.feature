Feature: The line
  Pull requests merge one at a time, in the order they joined.

  Scenario: The first PR to join gets the turn
    Given an empty line
    When android adds PR 771
    Then the line is 771
    And it is the turn of PR 771

  Scenario: Later PRs join at the end
    Given the line is 771, 774
    When site adds PR 776
    Then the line is 771, 774, 776
    And it is the turn of PR 771

  Scenario: Adding a PR twice changes nothing
    Given the line is 771, 774
    When android adds PR 771
    Then the command succeeds
    And it says "771 is already in line, number 1"
    And the line is 771, 774
    And nothing is added to the log

  Scenario: A dropped PR that comes back joins at the end
    Given the line is 771, 774
    And PR 771 was dropped because "tests fail"
    When android adds PR 771
    Then the line is 774, 771

  Scenario: Moving a PR to go next
    Given the line is 771, 774, 776
    When site moves PR 776 to go next
    Then the line is 771, 776, 774

  Scenario: Moving a PR ahead of another
    Given the line is 771, 774, 775, 776
    When site moves PR 776 before PR 775
    Then the line is 771, 774, 776, 775

  Scenario: Nothing can be moved ahead of the front PR
    Given the line is 771, 774
    When site moves PR 774 before PR 771
    Then the command is refused
    And it says "771 has the turn"
    And the line is 771, 774

  Scenario: The front PR can't be moved
    Given the line is 771, 774, 776
    When android moves PR 771 before PR 776
    Then the command is refused
    And it says "771 has the turn"
    And the line is 771, 774, 776

  Scenario: Showing an empty line
    Given an empty line
    When someone shows the line
    Then the command succeeds
    And it says "The line is empty"

  Scenario: Showing how long the front PR has had its turn
    Given the line is 771, 774
    And PR 771 got its turn 22 minutes ago
    When someone shows the line
    Then it says "front for 22 min"
