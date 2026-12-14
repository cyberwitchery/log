---
title: "chatops with alembic"
date: 2026-12-13
author: "Erik Svedäng"
slug: chatops
tags: [alembic, tutorial, tooling]
summary: ""
"links?": true
links:
    - label: alembic
      url: https://gitlab.com/cyberwitchery/alembic
    - label: Slack
      url: https://slack.com
---

**disclaimer:** this makes use of certain features only available in
alembic ops, the commercial layer on top of alembic.

to make ci/cd workflows more visible and easier to interact with, it
is often desirable to expose them via chat services and bots, using a
methodology also known as "chatops". for alembic, this can help team
members to keep up to date with the latest updates to the system,
controlling whether changes should be applied, and also handling
permissions for who can approve them.

here's a short video demoing how this feature works in practice:

VIDEO

## prerequisites

now we're going to take a look at how you can set all of this up for
your own environment. to follow along, you need a working alembic
system and a slack server where you have the permissions to install
apps. you also need to get hold of `alembic-controller` &mdash; a small
utility that is part of `alembic-ops`. please get in touch if this is
of interest to you!

## creating the slack app

first, you need to create a slack app dedicated to alembic. go to
[https://api.slack.com/apps](https://api.slack.com/apps) and click
"Create New App", then choose "Starter app". give the app a name and
choose which workspace it should be created in. after reviewing,
choose "Create and Install". follow the instructions until you end up
on the settings page for the new app (it should be on a page with a
url in the shape of `https://app.slack.com/app-settings/<token-a>/<token-b>/general`).

under the Settings heading on the left, go to Socket Mode and turn
this feature on. it will allow `alembic-controller` to communicate
with slack using websockets.

at the same time, also make sure that Interactivity is turned on under
"Interactivity & Shortcuts".

## tokens

now make the app-level token. create an xapp-… token under "Basic
Information" → "App Level Tokens", with the connections:write scope.

set the bot scope. under "OAuth & Permissions", give the bot token the
chat:write scope.

## installation & permissions

install the app to the workspace and copy the bot token
(xoxb-…). then add the bot to a channel. right now anyone with access
to that channel can use the app, so you might want to restrict that.

for more control, you can further restrict who can actually press the
"Approve" and "Deny" buttons in the app. to do that, collect the
member IDs of those users by opening their profile and click "Copy
member ID"  (the ids looks like `U0123456`).

## local setup

to make alembic-controller work properly, you need a config file named
`alembic-controller.yaml` in its working directory. at the very least,
it should contain the following fields:

```yaml
chatops_backend: Slack
slack_channel:
slack_approvers:
cli_path: (if alembic isn't on PATH)
```

keep the tokens out of the file. pass them as environment variables
named `ALEMBIC_CONTROLLER_SLACK_BOT_TOKEN` and
`ALEMBIC_CONTROLLER_SLACK_APP_TOKEN`.

## tuning (optional)

you can also set `approval_timeout_secs` (default 3600),
  `notify_noop_plans`, `echo_plan_output` and
  `slack_reconnect_attempts`. check out the readme for
  alembic-controller if you need more info.

## running it

running this step manually might seem slightly unrealistic, it's of
course more plausible that you'd want it as part of a ci pipeline
scheduled to run daily, or similarly. anyways, to see if the whole
thing works, run:

```bash
alembic-controller plan --backend netbox --file ir.yaml
```

then switch over to the slack channel and approve or reject the plan.


## limitations

note that only one run per app token can wait
  for approval at once, so give concurrent pipelines separate Slack
  apps.

in a ci setup, you'd also want to handle exit codes (0 means success,
  3 rejected, 4 timed out, and 75 an apply that the run stopped
  partway). you'll also need to keep what a resume needs. on a
  temporary ci runner, save alembic-controller-plan-*.json and the
  journal so a stopped apply can resume.
