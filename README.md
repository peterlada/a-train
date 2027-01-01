# a-train

![a-train: an A made of rails running uptown, with piano keys for sleepers and a red stop at the top; a subway car is the hyphen](logo/a-train.svg)

Merges pull requests one at a time, in the order you labelled them. It is a
small merge queue for a GitHub repo, made of labels and one workflow, with no
server.

Named after "Take the A Train", Duke Ellington's signature tune. Billy Strayhorn
wrote it from Ellington's directions to his home in Harlem, which began with
that train. The logo is those directions: the rails run uptown, and home is the
stop at the top. Say "the A train".

## Using it

- Add the label **`merge`** to a pull request. First labelled, first merged.
- Add **`merge next`** to go ahead of the others. The PR that is merging now
  keeps its turn.
- Take the label off to leave the line, even while the PR is merging.
- The pinned issue **Merge queue** shows what is merging, who is next and what
  merged last. Editing it changes nothing: the labels decide.

When a PR's turn comes, it takes in `main` if it is behind, and GitHub's
auto-merge merges it when its required checks pass. Only that PR is updated,
so each one runs its CI once.

A PR that can't merge gives up its turn: the label comes off, a comment says
why, and the next PR goes. That happens when CI fails, when it conflicts with
`main`, when it is a draft, when it needs a review, when it goes into another
branch, or when someone who isn't allowed to added the label. Put the label
back to rejoin, at the end of the line.

Two things it doesn't do:

- It doesn't know when one PR needs another. Label them in the order they
  should merge.
- It waits for a required check that never reports. Take the label off to let
  the others go.

## Setting it up in a repo

1. **Make a GitHub App** (once, for all your repos), with no webhook and these
   repository permissions: contents, issues, pull requests and workflows, read
   and write; checks and commit statuses, read. Install it on the repo.
   It needs its own app because GitHub doesn't start CI or deploys for what a
   workflow's built-in token does.
2. **Store its keys** in the repo: the client ID as the variable
   `A_TRAIN_CLIENT_ID`, the private key as the secret `A_TRAIN_KEY`.
3. **In the repo's settings**, turn on "Allow auto-merge", and give `main` a
   ruleset with required checks and "Require branches to be up to date".
   [examples/ruleset.json](examples/ruleset.json) can be imported.
4. **Make the labels** `merge` and `merge next`.
5. **Copy [examples/a-train.yml](examples/a-train.yml)** to
   `.github/workflows/`. Set who may label, your timezone, and the name of your
   CI workflow if it isn't "CI".

While this repo is private, other repos can only use it after Settings →
Actions → General → Access → "Accessible from repositories owned by…".

To run it by hand, for example after changing the setup: Actions → a-train →
Run workflow.

## How it works

Each run of [a_train.py](a_train.py) reads the labels and when they were added,
works out whose turn it is, does the next step and ends. It keeps nothing
between runs, so a run that is skipped or repeated does no harm. Nothing runs
while a PR waits for its CI.

Each run takes under a minute on GitHub's smallest runner, so a merge costs
about a cent.

It starts when a merge label is added or removed, when a PR is closed or
merged, and when CI fails.

## Working on it

The scenarios in [features/](features/) say what it should do; they run against
a fake GitHub in `tests/`.

```bash
uv run pytest
```

To see what it would do in a repo without changing anything:

```bash
GH_TOKEN=$(gh auth token) python3 a_train.py --repo owner/name --dry-run
```
