---
title: "gitops"
date: 2026-12-13
author: "Erik Svedäng"
slug: gitops
tags: [tutorial, tooling]
summary: ""
"links?": true
links:
    - label: What is GitOps?
      url: https://about.gitlab.com/topics/gitops/
    - label: GitLab
      url: https://gitlab.com
---

*gitops* is an operational framework used by software teams. it makes
git and git hosting services like Github or Gitlab into the focal
point of all development, leveraging concepts such as pull requests
and continuous integration. by automating tasks that used to be done
manually, the risk of error is diminished and less time is spent on
infrastructure minutia. another common term for this way of working is
*IaC*; "infrastructure as code".

the gitops/IaC mindset works really well with how alembic is designed;
our human-readable files are a great fit for version control. by
commiting plans to a repo and having people approve the proposed
changes before they go live increases accountability and makes the
history of your system trackable.

in this article we'll take a look at how to set up a gitops workflow
that interacts with alembic. this example will use gitlab, because
we support it out of the box. github and other similar services all
would work roughly the same though, get in touch if you want help
setting that up!

## motivational video

here's a video of how a simple gitops workflow with alembic can look
in practice:

VIDEO

## the workflow, explained

to recap the video, here are the steps you're supposed to take:

1. you make some kind of change to your schema or mappings
2. make a merge request (MR) on gitlab
3. the


to make all of that awesomeness work, there's some necessary
setup. let's go through it!

## prerequisites

to get the above features to work, you need a few things:

1. an inventory file that is compatible with one or more alembic
   backends (adapters), e.g. netbox or nautobot.
2. a gitlab account. a free account will have a few minor limitations, but will
   work fine for this example.
3. some experience working with alembic. since gitlab and their ci
   system has a lot of built-in waiting time, it is much faster to learn
   the basics of alembic locally before trying to get it to work in a
   gitops setting.
