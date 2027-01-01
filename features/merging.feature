Feature: Merging
  One PR at a time takes in main, runs its CI once and merges.

  Background:
    Given pull requests 771, 774 and 780 are open and their CI passes
    And only peterlada may label

  Scenario: An up-to-date PR with green CI merges at once
    When peterlada labels 771 "merge"
    Then 771 is merged
    And 771 was updated 0 times

  Scenario: A PR that is behind is updated, then merges when CI passes
    Given 771 is behind main
    When peterlada labels 771 "merge"
    Then 771 is merging
    And 771 was updated once
    When CI passes on 771
    Then 771 is merged

  Scenario: Only the PR at the front is updated
    Given 771, 774 and 780 are behind main
    And peterlada labelled 771, 774 and 780 "merge" in that order
    When CI passes on 771
    Then 771 is merged
    And 774 is merging
    And 780 was updated 0 times

  Scenario: Every PR takes in main once, however long the line
    Given 771, 774 and 780 are behind main
    And peterlada labelled 771, 774 and 780 "merge" in that order
    When CI passes on 771
    And CI passes on 774
    And CI passes on 780
    Then 771, 774 and 780 are merged in that order
    And 771, 774 and 780 were each updated once

  Scenario: Someone merges another PR by hand in the meantime
    Given 771 is behind main
    And peterlada labelled 771 "merge"
    When peterlada merges 780 by hand
    Then 771 is merging
    And 771 was updated twice

  Scenario: CI that is still running is left alone
    Given CI is still running on 771
    When peterlada labels 771 "merge"
    Then 771 is merging
    And 771 was updated 0 times

  Scenario: The squash title ends with the number, once
    When peterlada labels 771 "merge"
    Then the commit title is "Change 771 (#771)"

  Scenario: A title that already ends with its number keeps it
    Given 771 is titled "Search: faster (#771)"
    When peterlada labels 771 "merge"
    Then the commit title is "Search: faster (#771)"
