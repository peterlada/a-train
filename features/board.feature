Feature: The board
  A pinned issue shows the order, so it can be read on a phone.

  Background:
    Given pull requests 771, 774 and 780 are open and their CI passes
    And 771, 774 and 780 are behind main
    And only peterlada may label

  Scenario: It shows what is merging and who is next
    When peterlada labels 774 "merge"
    And peterlada labels 771 "merge"
    Then the board says "**Merging now:** #774"
    And the board says "1. #771, labelled 1 Jan, 14:02"

  Scenario: It shows what merged last
    Given peterlada labelled 771 "merge"
    When CI passes on 771
    Then the board says "**Merging now:** nothing"
    And the board says "- #771, 1 Jan, 14:02"

  Scenario: There is only ever one, and it is pinned
    When peterlada labels 774 "merge"
    And peterlada labels 771 "merge"
    Then there is 1 board, and it is pinned

  Scenario: Editing it changes nothing
    Given peterlada labelled 771 and 774 "merge" in that order
    When someone empties the board
    And peterlada labels 780 "merge"
    Then 771 is merging
    And the line is 774, 780
