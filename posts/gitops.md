---
title: "gitops"
date: 2026-12-13
author: "Erik Svedäng"
slug: gitops
tags: [tooling]
summary: ""
"links?": maybe
links:
    - label: ?
      url: https://github.com/cyberwitchery/???
---

*gitops* is an operational framework, used by software teams, that
makes git and git hosting services like Github or Gitlab into the focal
point of all their development. by automating tasks that used to be done
manually, the risk of error is diminished and less time is spent
on infrastructure minutia.

this mindset fits well with how alembic is designed; our file-based
workflow is a great fit for version control. by commiting plans to a
repo and having people approve the proposed changes before they go
live increases safety and makes the history of your system trackable.

in this article we'll take a look at how to set up a gitops workflow
that interacts with alembic.
