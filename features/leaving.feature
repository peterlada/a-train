Feature: Leaving the line
  A PR that can't merge gives up its turn and says why. The line goes on.

  Background:
    Given pull requests 771, 774 and 780 are open and their CI passes
    And 771, 774 and 780 are behind main
    And only peterlada may label

  Scenario: CI fails
    Given peterlada labelled 771 and 774 "merge" in that order
    When CI fails on 771 in "Test (1)"
    Then 771 is not merged
    And 771 has no merge label
    And the last comment on 771 says "Test (1)"
    And 774 is merging

  Scenario: A check that isn't required fails
    Given peterlada labelled 771 "merge"
    When CI passes on 771 but "SwiftLint", which isn't required, fails
    Then 771 is merged

  Scenario: A conflict with main
    Given 771 conflicts with main
    When peterlada labels 771 "merge"
    And peterlada labels 774 "merge"
    Then 771 has no merge label
    And the last comment on 771 says "conflict"
    And 774 is merging

  Scenario: A draft
    Given 771 is a draft
    When peterlada labels 771 "merge"
    Then 771 has no merge label
    And the last comment on 771 says "draft"

  Scenario: A PR for another branch than main
    Given 771 is a pull request into "ios-1.3"
    When peterlada labels 771 "merge"
    Then 771 has no merge label
    And the last comment on 771 says "ios-1.3"

  Scenario: A PR from a fork that is behind
    Given 771 comes from a fork
    When peterlada labels 771 "merge"
    Then 771 has no merge label
    And 771 was updated 0 times
    And the last comment on 771 says "fork"

  Scenario: A PR from a fork that is up to date
    Given 771 comes from a fork
    And 771 is up to date with main
    When peterlada labels 771 "merge"
    Then 771 is merged

  Scenario: A review is still needed
    Given 771 needs a review
    When peterlada labels 771 "merge"
    Then 771 has no merge label
    And the last comment on 771 says "review"

  Scenario: Peter changes his mind while it is merging
    Given peterlada labelled 771 and 774 "merge" in that order
    When peterlada takes "merge" off 771
    And CI passes on 771
    Then 771 is not merged
    And 774 is merging

  Scenario: The PR that is merging is closed
    Given peterlada labelled 771 and 774 "merge" in that order
    When peterlada closes 771
    Then 774 is merging

  Scenario: main has no required checks
    Given main has no required checks
    And 771 is up to date with main
    When peterlada labels 771 "merge"
    Then 771 is not merged
    And the last comment on 771 says "required checks"

  Scenario: Auto-merge that someone else turned on is left alone
    Given peterlada turned on auto-merge on 780 by hand
    When peterlada labels 771 "merge"
    Then 771 is merging
    And auto-merge is still on for 780
