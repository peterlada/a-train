Feature: The order
  First labelled, first merged. The labels on GitHub are the queue.

  Background:
    Given pull requests 771, 774 and 780 are open and their CI passes
    And 771, 774 and 780 are behind main
    And only peterlada may label

  Scenario: The PR labelled first goes first, whatever its number
    When peterlada labels 774 "merge"
    And peterlada labels 771 "merge"
    Then 774 is merging
    And the line is 771

  Scenario: Labelled in the same second, the lowest number goes first
    When peterlada labels 780, 771 and 774 "merge" at the same time
    Then 771 is merging
    And the line is 774, 780

  Scenario: Taking the label off and putting it back means the back of the line
    Given peterlada labelled 771, 774 and 780 "merge" in that order
    When peterlada takes "merge" off 774
    And peterlada labels 774 "merge"
    Then 771 is merging
    And the line is 780, 774

  Scenario: "merge next" jumps the line but not the PR that is merging
    Given peterlada labelled 771 and 774 "merge" in that order
    When peterlada labels 780 "merge next"
    Then 771 is merging
    And the line is 780, 774

  Scenario: A PR that is waiting can be moved up with "merge next"
    Given peterlada labelled 771, 774 and 780 "merge" in that order
    When peterlada labels 780 "merge next"
    Then 771 is merging
    And the line is 780, 774

  Scenario: A label from someone else doesn't count
    When peterlada-bot labels 771 "merge"
    Then nothing is merging
    And 771 has no merge label
    And the last comment on 771 says "peterlada-bot"

  Scenario: Anyone may label when nobody is named
    Given anyone may label
    When peterlada-bot labels 771 "merge"
    Then 771 is merging
