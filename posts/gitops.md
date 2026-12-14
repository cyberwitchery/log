---
title: "how to use gitops with alembic"
date: 2026-12-13
author: "Erik Svedäng"
slug: gitops
tags: [alembic, tutorial, tooling]
summary: "a look at the benefits of gitops, how to use it with alembic, and how to set it up"
"links?": true
links:
    - label: What is GitOps?
      url: https://about.gitlab.com/topics/gitops/
    - label: alembic pipeline
      url: https://gitlab.com/cyberwitchery/alembic-pipeline
    - label: GitLab
      url: https://gitlab.com
---

as systems grow large, manual methods for managing infrastructure stop
scaling with them. keeping everything in sync becomes cumbersome and
busywork slows development speed. one possible antidote to these
problems is *gitops*, an operational framework used by many it teams
of today. this way of working turns git and git hosting services like
github or gitlab into the focal point of all development, leveraging
concepts such as pull requests and continuous integration. by
automating tasks and turning one-off practices into generalized
workflows, the risk of error is diminished and less time is spent on
minutiae. another common term for this way of working is *IaC*;
"infrastructure as code".

the gitops/IaC mindset works really well with how alembic is designed;
our human-readable files are a great fit for version
control. committing plans to a repo and having people approve the
proposed changes before they go live increases accountability and
makes the history of your system trackable.

in this article we'll take a look at how to set up a gitops workflow
that interacts with alembic. this example will use gitlab, because
that's what we support out of the box. github and other similar
services all work roughly the same though, get in touch if you want
help setting that up!

## motivational video

here's a video of how a simple gitops workflow with alembic can look
in practice:

<figure class="post-video">
<iframe src="https://www.youtube-nocookie.com/embed/t-wL3AJbnTE" title="a gitops workflow with alembic" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<figcaption>fig. 1: a gitops workflow with alembic (<a href="https://www.youtube.com/watch?v=t-wL3AJbnTE">watch on youtube</a>)</figcaption>
</figure>

## the workflow, explained

to recap the video, there are two main ways an alembic-oriented
gitops workflow will trigger:

### a) your source of truth changes

a source of truth (SoT) is the system that alembic pulls information
*from*. you're supposed to only have one of those! its data can
still be pushed out into a multitude of other systems though.

1. the SoT changes, e.g. information about an object is updated.
2. a team member manually creates a new pipeline via the gitlab user
   interface.
3. that pipeline runs and opens a merge request (MR), listing the
   planned changes for each backend.

### b) the schema changes

1. a team member makes a change to the schema or a
   transform script of any of the targets. the change is pushed to a
   feature branch on gitlab.
2. a merge request (MR) is opened, which automatically creates a
   pipeline and runs it.
3. the planned effects of the changes are posted as a follow-up
   comment on the MR. plans that delete objects or provision schema
   are flagged.

### optional approval

the final step of the gitops workflow is shared between *a* and *b*:

4. when a maintainer or owner[^1] approves the MR, it is merged and its
   planned changes are applied to your running system. a manual merge
   also counts as approval and has the same effect. if the MR is
   instead closed, no changes are propagated and everything stays the
   same.

## the setup

the rest of this article will go into detail on how to configure your
own system so that it can do all the things described above.

## prerequisites

you'll need a few things:

1. a source of truth that is compatible with alembic, for example
   netbox or nautobot. ideally you also have one or more consumers of
   that information, i.e. "targets"
2. a machine that will run alembic with git, yq, curl and bash >=4.4 installed
3. a gitlab account.
4. some experience working with alembic. since gitlab and their ci
   system has a lot of built-in waiting time, it is much faster to learn
   the basics of alembic locally before trying to get it to work in a
   gitops setting.

## the repo

the next step is to create a repo which will become the central place
for storing your complete gitops configuration. set it up so that you
have a local copy which is synced with a remote on gitlab. next,
create a file called `.gitlab-ci.yml` (not `.yaml`!) in the root of
the repo and add the following code:

```yaml
include:
  - project: cyberwitchery/alembic-pipeline
    ref: v0.1.0
    file: gitlab-ci.yml

variables:
  ALEMBIC_PIPELINE_REF: main # same ref as the include
```

this will include code from `alembic-pipeline`, a public repo
published by cyberwitchery which will handle the ci scripting for you
&mdash; you only need to add the project specific configuration
files. let's start with the source of truth. it is defined by a file
named `source.yml`, which must go into a sub-directory named
`source`. the contents of the files should be the same as a regular
alembic [backend config
file](https://github.com/cyberwitchery/alembic/blob/main/docs/cli.md#backend-config). here's
an example of how it can look for netbox:

```yaml
backend: netbox
url: http://localhost:8000
```

password and token could be added in here too, but it is safer to keep
 those out of the repo and store them as ci/cd variables instead (e.g.
 `NETBOX_TOKEN`, see [environment
 variables](https://github.com/cyberwitchery/alembic/blob/main/docs/cli.md#environment-variables)).
 gitlab passes these to every job as environment variables, where
 alembic picks them up. we'll add one in the [gitlab
 token](#gitlab-token) section below, so add this one the same way.

next up is the
[schema](https://github.com/cyberwitchery/alembic/blob/main/docs/ir.md#schema),
this must be designed to work with your particular source of truth,
since the ci scripts will use it to perform `alembic import`.

when you're done with this step, the repository should look like this:

```
.
├── .gitlab-ci.yml
└── source
    ├── schema.yml
    └── source.yml
```

commit it and push everything to gitlab. this will add the pipeline to the
repo, but it won't do much until some additional things have been set up.

## the runner

in order for the pipeline running on gitlab to have an effect on your
actual system, it needs a way to run alembic commands on the machine
that can reach your source of truth and backend targets. this can be
done with a program called `gitlab-runner`, install it with your
package manager of choice.

now, in gitlab, go to Settings → CI/CD → Runners and click
"Create project runner". check "Run untagged jobs" and then press
"Create runner".

this will take you to a page that shows your runner token. copy it and
then register it with the runner like so:

```bash
$ gitlab-runner register --url https://gitlab.com --token glrt-TOKEN-GOES-HERE
```

when prompted for executor, choose "shell". you can now start the runner:

```bash
$ gitlab-runner run
```

finally, go back to the CI/CD settings page and under Runners →
Instance, turn off instance runners for this project (otherwise they
will pick up the job rather than your local runner).

## the pipeline

still, there's more setup to do! for the pipeline to trigger
automatically when there's a merge request, a
[webhook](https://en.wikipedia.org/wiki/Webhook) is required.

on gitlab, go to Settings → CI/CD → Pipeline trigger tokens and
click "Add new token". after setting a description and possible
expiration date, generate the token and copy it to your
clipboard. then go into Settings → Webhooks and select "Add new
webhook". the url must be constructed from both the project id of your
repository (which is found on the project's "General Settings" page,
next to its name), and the pipeline trigger token just created. put
them together using the following shape:

```
https://gitlab.com/api/v4/projects/<project-id>/ref/main/trigger/pipeline?token=<triggertoken>&variables[ALEMBIC_EVENT]=approval
```

paste the url into "URL" and check the trigger only for "Merge request
events" (leave ssl verification on). finish up this step by pressing
"Add webhook".

## gitlab token

for the pipeline to get the necessary rights (e.g. to create its own
merge requests, among other things) it needs an access token. on a
paid (premium or ultimate) gitlab plan you can use a project access
token: go to Settings → Access tokens, click "Add new token", set
"Role" to "Maintainer" and select the "api" scope. on a free plan, use
a personal access token instead (avatar → Edit profile → Access
tokens, scope "api"), ideally from a dedicated bot account that you
add to the project as a maintainer; otherwise everything the pipeline
does will show up as you.

under Settings → CI/CD → Variables click "Add variable", make sure
it is set to "Masked", and turn "Protected" off. in "Key", write
"GITLAB_TOKEN" and as its value, use the token copied from access
tokens.

**warning** &mdash; since the api key is not protected, anyone with
access to the repo will have write access to the targets!

## target backends

at this point, we could actually run the pipeline (doing so would be a
good check for making sure that things are correctly set up!) by going
to the "Pipelines" page of the repo and clicking the "New pipeline"
button. leave all the settings as is and press "New pipeline" again to
make it run. go back to the pipeline page to inspect how things are going.

it just won't be very interesting since the imported data isn't pushed
out to any other backends, a.k.a. *targets*. to add those, create another
directory in the root of your repository and name it `targets`. in
there, add an alembic backend config file for each target you
desire. make sure that the executables for any external adapters are on
your path, or that the paths are set correctly in relationship to what
directory gitlab-runner uses (this can be
[configured](https://docs.gitlab.com/runner/configuration/advanced-configuration/#the-runnerscustom_build_dir-section)).

of course, we often need to modify the ir a bit to make it fit our
targeted system. this is supported via transform scripts added to yet
another subdirectory called `transforms`. in there, add a script for
each backend named `map.<target-name>.yml` (the target-name must match
the name used for its backend config in `/targets`). adding this is
optional; if a target doesn't have a transform it will fall back to a
default implementation that passes every object through unmodified.

## target classification

the logic in `alembic-pipeline` divides targets into two different
groups: drive and emit. a drive target both reads and writes data
(netbox, nautobot, infrahub, and the generic adapter all qualify). an
emit target is write-only (the django adapter is a good example of
this). emit targets are applied immediately in the MR pipeline, with
their files committed for review, while drive targets wait for
approval.

the pipeline writes the files of each target to these locations
(only emit targets have renders):

- the ir goes to `ir/resolved.<target>.yaml`
- the plan goes to `out/plan.<target>.yaml`
- emit renders go to `out/<target>/`

read-only adapters (such as peeringdb) can't be targets; they only
make sense as a source of truth.

## handling drift

it's possible that your targets will change without first going
through the gitops workflow, making them diverge from the ir that is
in the `main` branch of your repo. such changes are defined as *drift*
and the pipeline can detect it when it runs on `main` for *drive*
targets, opening an issue that describes the change. make it a
scheduled run if you want to be notified of drift without having to
manually run the pipeline.

to enable this, make sure that the "Issues" feature is turned on in
gitlab, without it the drift report will only go to the job log (where
it is easily missed).

## finishing touches

at this point, it's a good idea to set "allowed to push" to no one for
the main branch of your repo. that will enforce the merge request
workflow, so that someone can't accidentally push directly to main
(which won't trigger the ci script).

another loophole is that a merge request can be merged without the
pipeline finishing first, close that by going to Settings → Merge
requests → Merge checks and selecting "Pipelines must succeed".

to learn about more advanced topics, such as setting permissions for
who can run the approval jobs, or how to configure the targets
further, see the [readme for
alembic-pipeline](https://gitlab.com/cyberwitchery/alembic-pipeline).

## parting words

that's it! now you should have a working gitops setup that can be
extended with new backends as you see fit. each change to the schema
or mapping script will go through the merge request workflow and only
be applied after passing the review. propagating changes in data from
the source of truth to the target systems will work similarly; a
triggering of the pipeline and then review with a possible approval.

we hope that you enjoyed the article. if you try out the workflow,
please share any feedback on your experience with us!

[^1]: a user listed in `ALEMBIC_APPROVERS` also works.
