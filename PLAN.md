# Plan

## What it does

a-train keeps one line of pull requests per git repo and a record of every
change to it. You join the line, wait for your turn, merge, and say so.

It does not merge, run tests or talk to GitHub. Whoever holds the turn does
that. A script that merges by itself could be built on top later.

## Where the data lives

Like git's own data: plain files in a local folder, no server and no daemon.

    <git common dir>/a-train/
      log.jsonl    every change, one per line, oldest first
      lock         held while a change is written

The git common dir (`git rev-parse --git-common-dir`) is the main clone's
`.git`, and all its worktrees share it. So every worktree sees the same line,
nothing needs ignoring, and nothing is committed or pushed. The folder is made
on the first `add`; there is no `init`.

Another clone, another computer or a cloud session has its own line.

## Data schema

`log.jsonl` is the only source of truth. Lines are added and never edited, like
git's reflog. The line as it stands now is worked out by reading the log from
the top.

    {"n":1,"at":"2027-01-02T09:14:03Z","do":"add","pr":771,"by":"android","note":"storetools fix"}
    {"n":2,"at":"2027-01-02T09:15:40Z","do":"add","pr":774,"by":"site"}
    {"n":3,"at":"2027-01-02T09:16:10Z","do":"add","pr":776,"by":"site"}
    {"n":4,"at":"2027-01-02T09:17:22Z","do":"move","pr":776,"by":"site","before":774}
    {"n":5,"at":"2027-01-02T09:21:55Z","do":"done","pr":771,"by":"android","sha":"2692676"}
    {"n":6,"at":"2027-01-02T09:30:12Z","do":"drop","pr":776,"by":"ios","why":"tests fail"}

| Field | In | Meaning |
|---|---|---|
| `n` | all | Line number, from 1, no gaps |
| `at` | all | Time in UTC |
| `do` | all | `add`, `move`, `done` or `drop` |
| `pr` | all | Pull request number |
| `by` | all | Who made the change |
| `note` | `add`, optional | A few words for people reading the line |
| `before` | `move` | The PR it was put ahead of |
| `sha` | `done`, optional | The commit it became on main |
| `why` | `drop` | The reason |
| `anyway` | `add`, `done`, optional | `true` if a rule was overridden |

A PR is in one of four states, none of them stored: **front** (first in line,
its turn), **waiting**, **merged** or **dropped**.

`by` is `--by`, else `$A_TRAIN_BY`, else the current branch.

## Commands

| Command | What it does |
|---|---|
| `a-train` | Show the line |
| `a-train add 771 ["note"]` | Join at the end |
| `a-train wait 771 [--timeout MIN]` | Block until it is 771's turn |
| `a-train done 771 [SHA]` | 771 is merged; the next PR moves up |
| `a-train drop 771 --why "..."` | Leave the line without merging |
| `a-train move 776 --next` | Put it right behind the front PR |
| `a-train move 776 --before 774` | Put it ahead of another waiting PR |
| `a-train log` | Show the record, newest first |

    $ a-train
    1  #771  android  front for 6 min    storetools fix
    2  #776  site     waiting for 4 min
    3  #774  site     waiting for 5 min

A session's whole routine:

    a-train add 771 && a-train wait 771     # once approved; run in the background
    # update the branch, wait for CI, merge
    a-train done 771 2692676

A `wait` that times out names the front PR, who has it and for how long.

Exit codes: 0 yes or done, 1 refused, 2 wrong usage, 3 timed out. Refusals go to
stderr and say what to do instead.

## Rules

1. First come, first served, unless someone moves a PR. Join only once the PR is
   approved: nothing can pass the front PR, so one that can't merge blocks all.
2. The front PR keeps its turn. Nothing can be moved ahead of it, because its
   tests are probably running. Only `done` or `drop` ends a turn.
3. Adding a PR that is already in line changes nothing and succeeds.
4. `done` is refused when it isn't that PR's turn. If it really was merged, `--anyway`
   records it, so the record stays true.
5. Adding a merged PR is refused; `--anyway` undoes a mistaken `done`.
6. Anyone may drop any PR, with a reason. That is how a stuck line gets moving.
   a-train never drops one by itself; it shows how long the front PR has been
   there.
7. Two changes at once are written one after the other. The lock is the
   system's own file lock, which goes away if the process dies, so there is
   never a stale lock to delete.
8. A half-written last line, from a crash, is ignored and replaced by the next
   change. Any other damage stops a-train, which names the line and changes
   nothing.

## Building it

Python, standard library only, one file, installed with `uv tool install`. The
test cases in `features/` run with pytest-bdd against real temporary git repos
and the real command. Only the clock is faked.
