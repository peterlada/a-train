# Plan: Kodiak on Cloudflare

(1 January 2027. Nothing is built or deployed yet. Based on Kodiak's code and docs at release
0.62.0 and Cloudflare's docs as of today.)

[Kodiak](https://github.com/chdsbd/kodiak) is an open-source GitHub bot that merges labelled PRs
one at a time. This plan runs our own copy on Peter's Cloudflare account, for Mot du Jour only.

## In use

![Kodiak in use](diagrams/kodiak-in-use.svg)

**An ordinary merge.** Peter has approved PR 771. The session adds a label, and the rest is Kodiak's:

    gh pr edit 771 --add-label automerge

Peter can add the label too, from the GitHub app on a phone.

**What's going on?** Kodiak writes a status on each PR:

| Status on the PR | Meaning |
| --- | --- |
| `enqueued for merge (position=1st)` | Waiting, and next after the one being merged |
| `merging PR (updating branch)` | At the front, taking in `main` |
| `merging PR (waiting for status checks: …)` | At the front, CI is running |
| `merge complete` | Merged |

**Something urgent.** The `priority` label puts a PR at the front of those waiting:

    gh pr edit 776 --add-label automerge --add-label priority

**A conflict.** Kodiak comments on the PR, takes the label off and goes on with the next. The
session resolves it and adds the label again.

**CI fails at the front.** That PR doesn't merge, and the next one goes on. It keeps its label, so
it joins again once its checks pass.

**Changed your mind?** Take the label off.

**Kodiak doesn't tell the sessions anything.** One that wants to know whether its PR merged, hit a
conflict or failed CI has to look at the PR.

## What it's made of

![The parts of Kodiak on Cloudflare](diagrams/kodiak-parts.svg)

| Part | Job |
| --- | --- |
| GitHub App "merge bot" | Sends events from the repo; lets Kodiak update and merge PRs |
| Worker | The only way in. Checks each event's signature, and passes it on |
| Durable Object | Owns the one container: starts it, keeps it running |
| Container, 1 GiB | Kodiak's web server and worker, Redis for its queue, and Kodiak's refresh step |
| Cron trigger, every 10 minutes | Starts the container if it has stopped |

Kodiak needs Redis, and Cloudflare has none, so Redis runs in the same container. Its data is
wiped whenever Cloudflare restarts the container, which it may do at any time. That's fine,
because the labels on GitHub are the real list: the refresh step asks GitHub for every open PR
and rebuilds the queue. Kodiak has that step but doesn't run it by itself, so our start script
triggers it at each start and every 30 minutes. Two things to know:

- after a restart the order may change: the PR changed last goes first;
- GitHub doesn't send a missed event again, so a PR can wait up to 30 minutes for the next
  refresh.

## Steps

**1. GitHub App (Peter).** Make a private GitHub App in Peter's account, with the permissions
from [Kodiak's list](https://kodiakhq.com/docs/permissions) and the six events from
[its self-hosting page](https://kodiakhq.com/docs/self-hosting). Claude prepares the exact list;
Peter creates the app, as it makes a key that can write to the repo.

**2. Build it (Claude).** A new private repo, `~/dev/kodiak-cloudflare`, with:

- `Dockerfile`: Kodiak's published image, pinned to one exact version, plus Redis;
- a start script: Redis first, then Kodiak, then a refresh now and every 30 minutes;
- `src/index.ts`: the Worker and the Durable Object, about 100 lines;
- `wrangler.jsonc`: one container of the `basic` size, and the cron trigger;
- tests: a wrong signature is refused, a right one gets through, a stopped container starts.

**3. Try it on the Mac (Claude).** Run the container in Docker with a made-up key and send it
signed test events. Docker Desktop has to be running; it isn't now.

**4. Secrets and first deploy (Peter, then Claude).** Peter puts two secrets in the Worker; the
key goes in from its file and is never printed:

    base64 -i merge-bot.pem | npx wrangler secret put GITHUB_PRIVATE_KEY_BASE64
    npx wrangler secret put WEBHOOK_SECRET

**5. Prove it on a throwaway private repo (Claude).** With the same rule on `main` and a
one-minute CI job, check that:

- three labelled PRs merge in order, each updated at most once;
- a PR with a conflict and one with failing CI don't hold up the others;
- killing the container in the middle of a merge only delays it;
- a required check that never reports: see how long the queue stops, and that taking the label
  off frees it;
- the commit on `main` has the PR's title, with its number once;
- merging starts CI on `main`, and the deploy, as a merge by hand does.

**6. Switch Mot du Jour over (Claude, after Peter approves).** Install the app on the repo and
merge one PR with `.kodiak.toml` and the new rule in `CLAUDE.md`: add the label only after Peter
approves, and never merge by hand.

    version = 1

    [merge]
    automerge_label = "automerge"
    priority_merge_label = "priority"
    method = "squash"

    [merge.message]
    title = "pull_request_title"
    include_pr_number = false      # our PR titles already end with it

**7. Look back after 20 merges.** Keep it if no PR was updated more than once after its label
and nobody had to restart anything.

**Going back:** uninstall the GitHub App. Merging by hand works as before, straight away.

## Cost

About **$7 to $8 a month**, on top of the $5 Workers Paid plan that containers need.

| Always on, 730 hours | A month |
| --- | --- |
| Memory, 1 GiB | $6.35 |
| Disk, 4 GB | $0.69 |
| CPU, mostly idle | $0 to $0.90 |

That assumes nothing else in the account uses the plan's included amounts. CI minutes don't
change: one update and one run for each PR, as with a-train.

## Risks

- **The key.** Whoever gets it can write code and workflow files in the repo. It lives in the
  Worker's secrets and in the running container.
- **Old Python.** Kodiak's image runs on Python 3.8, which no longer gets security fixes. The
  Worker in front lets only signed GitHub events reach it.
- **A label is a merge.** `main` needs no approvals today, so the label alone merges, and any
  session can add it. Either Peter adds it, or `main` starts to require his approval.
- **One stuck check stops the queue.** If a required check never reports, Kodiak waits for it
  without a limit. Taking the label off frees the queue.
- **It's a service to look after:** updates of Kodiak, a container that may not start, and logs
  to read when a PR doesn't move.
- **Untested together.** Kodiak's docs only describe hosting it on Heroku. That's why steps 3
  and 5 come before the real repo.

## Still open

1. Is the account on the Workers Paid plan already?
2. Kodiak's authors run the same bot as a
   [free service for personal repos](https://kodiakhq.com/docs/billing). It would need only
   step 6, but they would hold the key. Is that ruled out?
