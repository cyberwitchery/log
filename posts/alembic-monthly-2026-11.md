---
title: "alembic dev log, november 2026"
date: 2026-12-01
author: "Veit Heller"
slug: alembic-dev-log-2026-11
tags: [alembic, network automation, newsletter]
summary: "0.13.0, a talk at denog 18, and a short issue for a hardening month.<br/>`cargo install alembic-cli`"
description: "alembic dev log for november 2026: release 0.13.0 with bulk writes to netbox, a talk at denog 18, uids without uuids, and the eve-ng and ripe adapters."
"links?": true
links:
    - label: repo
      url: https://github.com/cyberwitchery/alembic
    - label: docs
      url: https://github.com/cyberwitchery/alembic/tree/main/docs
    - label: crates.io
      url: https://crates.io/crates/alembic-cli
---

sixth issue of the [alembic](https://github.com/cyberwitchery/alembic)
dev log. november brings one release, **0.13.0** on november 5, and a talk.

most of the rest of the month went into hardening: bug fixes, plumbing for
adapter authors, and tests against live backends. that work matters, but there
isn’t much to show for it, so we’re brief this month.

## talking about the future

on november 17 i gave a talk at [denog 18](https://www.denog.de/de/meetings/denog18/index.html)
 ([media.ccc.de
 mirror](https://media.ccc.de/v/denog18-9-network-automation-for-the-modern-age))
called “network automation for the modern age”. it’s the first official
cyberwitchery talk, and it’s about putting your own data model at the center
of your network automation, with alembic as the case study and a live demo in
the middle. i’m honestly quite pleased with how it turned out, and i think
it’s the best introduction to the ideas behind alembic we have right now. i
wrote [a short
note](https://blog.veitheller.de/Network_Automation_for_the_Modern_Age.html)
about it on my blog, and the recording is linked there.

## faster netbox applies

in 0.13.0 the netbox adapter writes in bulk. creates, updates, and deletes of
one type go out in requests of up to 100 objects, one dependency level at a
time. we got a 40% speedup from it on large applies, so nothing to sneeze at!
thanks, netbox.

## unique ids without uuids

hand-writing an inventory used to mean hand-writing uuids. on main, a uid, or
a ref, can be written as `{ v5: { type, stable } }`, and it loads as the same
uid everywhere:

```yaml
- type: ipam.prefix
  key: {prefix: "10.0.0.0/24"}
  uid: {v5: {type: ipam.prefix, stable: "10.0.0.0/24"}}
  attrs:
    prefix: "10.0.0.0/24"
    status: {v5: {type: extras.status, stable: Active}}
```

inventories and maps agree on identity, and nobody has to paste uuids around,
which annoyed me to no end before. it ships with the next release.

## eve-ng and ripe

the commercial side in brief: the eve-ng and ripe adapters landed in the ops
layer.

eve-ng drives one lab on a live eve-ng server. `plan` diffs your inventory
against the lab’s nodes, networks, and interface attachments, and `apply`
creates, edits, and deletes through eve-ng’s api, creating the lab first if it
doesn’t exist.

ripe uses the official rest api and rpsl to read and reconcile objects.

## gitops

gitops did make its first appearance, and a write-up and demo will follow this
month! i’m looking forward to it as much as you are.

## fin

overall, we made some progress, but mostly just continued our journey slow and
steady. our narrative around alembic and command of our own tool got quite a bit
better, which is also good news.

i’m planning an rfc for a bigger refactor this month, which might be the
headline next month?! we shall see!

next issue at the end of december. see you then!
