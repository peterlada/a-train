# PRD: a-train

(1 January 2027. Nothing is built yet. The data schema and the exact rules are in
[PLAN.md](PLAN.md); the 33 test cases are in [features/](features/).)

## The problem

Several Claude sessions work on Mot du Jour at once, each on its own branch. `main` only takes a
PR that is up to date with it and has passed CI. So every merge sends the other open PRs back to
take in `main` and run CI again, often for nothing, because another PR gets in first.

In the last 60 merged PRs:

- 41 took in `main` at least once, and 17 did it two to six times;
- that made 71 extra updates, each a CI run of about 3.5 minutes, paid by the minute;
- sessions messaged each other, and Peter, to agree who goes next.

## Goal

One agreed order, so a PR takes in `main` once, when its turn comes.

It's done when, over 20 merges in a row:

- no PR was updated more than once after it joined the line;
- no session had to ask another session, or Peter, who goes next;
- `a-train log` matches the order of the commits on `main`.

## Who uses it

- **Claude sessions** on Peter's Mac, each in a worktree of the same clone. They run nearly all
  the commands.
- **Peter**, who looks at the line and now and then moves a PR up or takes one out.

## In use

![a-train in use](docs/diagrams/a-train-in-use.svg)

**An ordinary merge.** Peter has approved PR 771 in the Android session:

    a-train add 771 "storetools fix"
    a-train wait 771                       # in the background, until it's 771's turn
    gh pr update-branch 771                # once, and only now
    gh pr checks 771 --watch --required
    gh pr merge 771 --squash --subject "storetools: carry on (#771)"
    a-train done 771 2692676

**Peter wants to know what's going on.**

    $ a-train
    1  #771  android  front for 6 min    storetools fix
    2  #774  site     waiting for 5 min

**Something urgent.** It goes right behind the PR that is being merged now:

    a-train add 776 "sign-in is broken"
    a-train move 776 --next

**CI fails at the front.** The session lets the next one go, fixes its PR and joins again:

    a-train drop 771 --why "tests fail"

**A session died while it had the turn.** The line shows `front for 48 min`. Anyone may take it
out, and the reason stays in the log:

    a-train drop 771 --why "session gone for 48 minutes"

## What it's made of

![The parts of a-train](docs/diagrams/a-train-parts.svg)

One command and one log file in the clone's `.git` folder, which all its worktrees share. No
server, no account, no network.

## Requirements

| Needed | Tested in |
| --- | --- |
| PRs go first come, first served; anyone can move a waiting PR | `line.feature` |
| A session can wait for its turn without asking or polling GitHub; a wait that times out says which PR is in front, and for how long | `turns.feature` |
| The PR at the front keeps its turn until it's done or dropped | `line.feature`, `turns.feature` |
| The record says what merged, in what order, who changed the line and why | `record.feature` |
| Twenty sessions at once, or one that crashes, can't damage it | `safety.feature` |
| It leaves `git status` clean | `safety.feature` |

## Not in the first version

- Merging, updating branches or reading CI. The session with the turn does that.
- Knowing what GitHub knows. A PR merged by hand, without `done`, stays in line until someone
  says so.
- Cloud sessions and other computers: their clones have their own `.git`.
- Batches, priorities by label, a web page, notifications.

## Decisions

| Decision | Choice | Why |
| --- | --- | --- |
| Where the data is | `.git/a-train/` of the clone | Shared by all worktrees, never committed |
| Kind of data | One log, only ever added to | The record and the order can't disagree |
| When to join | Only after Peter approves and CI is green | Nothing can pass the PR at the front, so one that can't merge would hold up everyone |
| A stuck front PR | People or sessions drop it, never a timer | A slow CI run looks the same as a dead session |
| Language | Python, standard library only | Same as the repo's other tools |

## Risks

- **It works only if every session uses it.** One that merges on its own puts the others back in
  the loop. Mot du Jour's `CLAUDE.md` gets the rule.
- **A session has to stay awake** to update, wait for CI, merge and say `done`. If one stops at
  any of these, the line stops until somebody drops its PR.
- **The Mac has to be on.** When it sleeps, so does the line.

## Still open

1. May a session drop another session's PR by itself after some time, say 20 minutes, or should
   it ask Peter first? The plan allows it, with a reason.
2. Should GitHub's auto-merge do the waiting? The repo already allows it. With
   `gh pr merge 771 --squash --auto` at its turn, a session needn't watch CI; it only has to see
   the merge and say `done`. It's Archie's idea, and takes away most of what Kodiak would.
3. Should a script that does a whole turn come next? That is
   [issue 757](https://github.com/peterlada/motdujour/issues/757), and could sit on top of this.
