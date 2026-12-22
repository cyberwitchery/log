---
title: "divinate: checking whether you work the way you say you do"
date: 2026-12-22
author: "Veit Heller"
slug: divinate
tags: [security, tooling, release]
summary: "keep a record of how your software gets made and check your process against it<br/>`cargo install --git https://github.com/cyberwitchery/divinate`"
description: "divinate records how a team develops and releases software from github, gitlab and azure devops, and checks that record against provided rule sets."
"links?": true
links:
    - label: divinate
      url: https://cyberwitchery.com/divinate
    - label: repo
      url: https://github.com/cyberwitchery/divinate
    - label: docs
      url: https://github.com/cyberwitchery/divinate/tree/main/docs
---

a while back we wrote [divinate](https://cyberwitchery.com/divinate), a tool
that keeps us and the teams we work with honest.

divinate reads how a team develops and releases software from github, gitlab,
or azure devops, keeps what it read in a local directory, and checks it against
the rules the team says it works by.

it’s not an audit tool, and it doesn’t try to certify you. it collects evidence,
and defers judgement to those who know what’s going on in context.

## why

last year i wrote about [simple ssdlcs](https://blog.veitheller.de/Simple_SSDLCs.html)
on my personal blog, and how a small team can get to a secure development
process it actually uses. once you have one, it says something like “every
change is reviewed by someone other than its author”, and at some point an
auditor, a customer, or you yourself will want to know whether that’s true.

the answer is in your forge, but it’s spread over pull requests, ci runs, and
settings pages, and only the current state is known. so people click through
websites and take screenshots. divinate is meant to replace those screenshots.

instead of describing it more, let me show you!

## collecting

let’s point it at its own repository:

```console
$ divinate collect github:cyberwitchery/divinate
collected github:cyberwitchery/divinate: 225 records, 0 gaps
col_bba4f81d778a71e966aa
```

this took just under three minutes. it reads the last 90 days of issues, pull
requests, reviews, checks, and releases, plus the branch settings, and stores
every response as it arrived in a directory called `evidence/`. it only needs
read access. running it again adds a second collection, so a scheduled job
gives you a history, and `divinate ledger` shows what changed from one
collection to the next.

the runs are deterministic, and no llms do any sort of analysis at this point.

## checking

rules are written in yaml. the one below says that every change needs
approvals, given after the last commit, and that all required checks
have to pass before the merge:

```yaml
process: merged changes
items:
  kind: change
  when: merged
  into: default branch
steps:
  - name: reviewed
    event: approval
    by: someone else
    at least: required
    after: commit
    before: merge
  - name: validated
    event: check passed
    of: required checks
    before: merge
```

here is how we did (the output is much longer, this is the interesting part):

```console
$ divinate check changes.yaml
merged changes · github:cyberwitchery/divinate · as of 2026-12-22T21:48:05Z
changes merged 2026-09-23T21:45:16Z to 2026-12-22T21:45:16Z: 63 read, 62 into default branch

item                              reviewed     validated
...
github:cyberwitchery/divinate#7   broken       n/a
github:cyberwitchery/divinate#79  kept         broken
github:cyberwitchery/divinate#96  broken       kept
...

reviewed   46 kept, 16 broken
validated  37 kept, 1 broken, 24 n/a
```

not great! all 46 reviewed changes were written by our agent or by dependabot,
and approved by me. of the 14 i wrote myself, none was reviewed[^1]. the branch
asks for an approval, but admins can merge without one, and i’m an admin. i also
mostly work on this on my own these days, and i can’t approve my own work.

`#79` is a documentation change that our ci never ran on, i merged it anyway.
divinate notices these sorts of things and raises its eyebrows at me, as well it
should.

the 24 `n/a` were merged before we required any checks on that branch. github
keeps a history of its rulesets, and divinate holds each change to the rules as
they were when it was merged.

a broken rule doesn’t tell you that something is amiss yet, sometimes they might
be fine. i have excuses for most of the breaks, but those come cheap. an auditor
might see it differently.

another definition i tried wants someone else to answer every bug report within a
week, which seems like a fine rule. but all six of our bug reports broke it,
because nobody commented on them. i’d argue it’s simply a bad rule for a lab of
our size, and that we should drop it rather than start commenting on each other’s
bugs for show.

## not knowing

besides `kept`, `broken`, and `n/a`, a step can be `pending`, when there is
still time, or `cannot tell`.

what does `cannot tell` mean? if page three of your pull requests can’t be
loaded, “no change was merged without review” might well be true of pages one
and two. divinate records the whole list as a gap instead, with the reason, and
every rule that needed it answers `cannot tell`.

## handing it over

`evidence/` is a directory of files, so you can give it to someone else. they
can check that it’s intact, without a login or network access:

```console
$ divinate verify
verified 1 collections and 381 transcripts
```

and this is what happens after i change one word in a copy:

```console
$ divinate verify
error: verification failed: collection col_bba4f81d778a71e966aa does not match its contents (col_292994b823b050bdd136)
```

`verify` also derives every record again from the stored responses. after that,
the recipient can run their own rules on your data, since results are never stored
in it.

it has a limit, though. the directory isn’t signed, and someone determined
enough can make one up from scratch that verifies. an auditor who worries about
that should get read access and collect for themselves, or sign the archive
cryptographically.

also, treat `evidence/` like the repository it came from. it holds comments,
diffs, scanner alerts, and, if your token may read github’s secret scanning
alerts, the detected secrets in plain text. the [security
page](https://github.com/cyberwitchery/divinate/blob/main/docs/security.md) has
the full list of gotchas.

## extending it

when the yaml isn’t enough, a pack can take over. that’s a program in any
language that reads json and answers with json, much like [external
adapters](https://cyberwitchery.com/log/writing-an-external-adapter.html) in
alembic. it can judge items, ship ready-made rules, or read another system.
there’s one in the repository that looks up the sboms attached to your releases
in [osv](https://osv.dev).

**disclaimer:** divinate is open source under apache-2.0. we also maintain a
commercial pack with ready-made change governance rules, mapped to iso 27001,
as well as one for agent governance. more packs are in the works. let us know if
you want to take them for a spin!

## where it is

divinate is early. there is no release yet, it’s not on crates.io, and the
formats may still change. it runs, though, and the [getting started
guide](https://github.com/cyberwitchery/divinate/blob/main/docs/getting-started.md)
uses our repository, so you can follow along and see whether i’ve started
getting my changes reviewed.

if you do security reviews or compliance work, i’d like to hear what you have to
check and where this falls short. [write to us](mailto:contact@cyberwitchery.com).

[^1]: that leaves two of the 16, one by our agent and one by dependabot. i merged
those without an approval as well. i can no longer remember why.
