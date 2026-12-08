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

a software systems grow large, manual methods for managing
infrastructure stops scaling and busywork slows development speed. an
antidote to this is *gitops*, an operational framework used by many
software teams of today. this way of working turns git and git hosting
services like github or gitlab into the focal point of all
development, leveraging concepts such as pull requests and continuous
integration. by automating tasks and turning development practices
into configuration files, the risk of error is diminished and
less time is spent on infrastructure minutia. another common term for
this way of working is *IaC*; "infrastructure as code".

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

to recap the video, there are two main ways an alembic-oriented
gitops workflow will trigger:

### a) your source of truth changes

a source of truth (SoT) is the system that alembic pulls information
*from*. you're supposed to only have one of those! the data there can
be pushed out into a multitude of other systems though.

1. the SoT changes, e.g. information about an object is updated.
2. a workflow named "???" is triggered manually on gitlab.
3. the workflow opens a merge request (MR) with information about the
   planned changes to the other adapters.

### b) the schema changes

1. you make some kind of change to your schema (or mappings).
2. open a merge request (MR) on gitlab, wait until the triggered
   workflows have finished.
3. the effects of the changes are posted as a comment on the MR.

### optional approval (shared)

4. if someone approves or merges the MR, the changes are applied to
   your running system. if the MR is closed instead, no changes are
   propagated and everything stays the same.


## setup

to get the above features to work, you'll need a few things:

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
