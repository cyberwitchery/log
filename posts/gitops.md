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
    - label: alembic pipeline
      url: https://github.com/cyberwitchery/alembic-pipeline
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

to recap the video, here's how things are supposed to work:

### a) changes to your source of truth

a source of truth (SoT) is the system that alembic pulls information
*from*. you're supposed to only have one of those! the data there can
be pushed out into a multitude of other systems though.

1. the SoT changes, e.g. information about an object is updated
2. a workflow named "???" is triggered manually on gitlab
3. the workflow opens a merge request (MR) with information about the
   planned changes to the other adapters

### b) changes to the schema

1. you make some kind of change to your schema (or mappings)
2. open a merge request (MR) on gitlab, wait until the triggered
   workflows have finished
3. the effects of the changes are posted as a comment on the MR

### step 4 (shared); optional approval

4. if someone approves or merges the MR, the changes are applied to
   your running system. if it is instead closed, no changes are
   propagated and everything stays the same.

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

## the repo

the next step is to create a repo which will become the central place for
storing all the files and information necessary. set it up so that you
have a local copy which is synced with a remote on gitlab. next,
create a file called `.gitlab-ci.yaml` in the root of the repo and add
the following code:

```
include:
  - project: cyberwitchery/alembic-pipeline
    ref: main
    file: gitlab-ci.yml

variables:
  ALEMBIC_PIPELINE_REF: main # same ref as the include
```
