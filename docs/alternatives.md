# Alternatives

a-train is small on purpose. One of these may suit you better. The facts come
from each project's own pages, read on 1 January 2027; none of them was tried
out for this list.

## GitHub's own merge queue

The [built-in queue](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request-with-a-merge-queue)
is the one to use if you can. It works in public repos owned by an
organization, and in an organization's private repos on GitHub Enterprise
Cloud. Repos of a personal account can't have it, which is why a-train exists.

## Kodiak, the closest one

[Kodiak](https://github.com/chdsbd/kodiak) also merges labelled pull requests
one at a time and updates only the one at the front.

| | a-train | Kodiak |
| --- | --- | --- |
| Runs | In your repo's GitHub Actions | As a hosted service, or on your own server with Redis |
| Who holds a key to your repo | Your repo's secrets | The hosted service, or your server |
| Cost | About a cent a merge in a private repo, nothing in a public one | [Free](https://kodiakhq.com/docs/billing) for personal use and public repos; $4.99 a month per active user for an organization's private repos. Your own server costs what the server costs |
| Shows the order | One pinned issue | A status on each pull request |
| Settings | Who may label, and a timezone | Many: merge methods, commit messages, updating branches, dependency updates |
| Size | One Python file | A full service, in use for years |
| Licence | MIT | AGPL-3.0 |

Choose Kodiak if you want its settings, or nothing of your own to set up: with
the hosted service you install an app and add a short file. Choose a-train if
you don't want to give another service write access, or to run a server.

## Hosted services for teams

These test pull requests together with the ones ahead of them, several at a
time. They merge much faster than one at a time when CI is slow and the team
is large.

| | Free plan | Good to know |
| --- | --- | --- |
| [Mergify](https://mergify.com/pricing) | Up to 5 users on private repos; open source | Also has a version for your own network |
| [Trunk Merge Queue](https://trunk.io/pricing) | Up to 5 committers | Can keep going past flaky tests |
| [Graphite](https://graphite.com/pricing) | None that lists the merge queue | Made for stacked pull requests |

## Local queues for coding agents

These run on your own computer, where they also run the tests. That saves CI
minutes, but they only work while that computer is on.

| | Runs on | How it lands work |
| --- | --- | --- |
| [AGCoord](https://github.com/xu-hao/agcoord) | Linux | Merges the pull request after running your tests; also shares out CPU and memory |
| [Claude Code Merge Queue](https://github.com/funador/claude-code-merge-queue) | Node | One worktree and port per agent, landing one at a time |
| [local-merge-queue](https://github.com/megan-holstein/local-merge-queue) | Node | You approve each branch; it lands them one at a time |
| [mergetrain](https://github.com/yongjip/mergetrain) | Python | Tests queued branches together and pushes after you approve |
| [Queuekeeper](https://github.com/vocaro/queuekeeper) | macOS | Batches changes, and manages simulators and test devices |

## No longer developed

[bors-ng](https://github.com/bors-ng/bors-ng), which made this way of merging
popular, is archived and points to GitHub's own queue. The Rust project has
[its own bors](https://github.com/rust-lang/bors), written for its repos.
