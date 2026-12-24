---
title: "chatops with alembic"
date: 2026-12-24
author: "Erik Svedäng"
slug: chatops
tags: [alembic, tutorial, tooling]
summary: "how to control alembic from your slack channel"
"links?": true
links:
    - label: repo
      url: https://github.com/cyberwitchery/alembic
    - label: slack
      url: https://slack.com
---

**disclaimer:** this makes heavy use of features only available in
alembic ops, the commercial layer on top of alembic.

a little while back we took a look at how to set up and use [gitops
for alembic](https://cyberwitchery.com/log/gitops). this is a great
workflow for teams of people comfortable with git, who like the idea
of keeping their infrastructure as code. for other workplaces and
situations, gitops may be a bit too heavy handed. if you mainly want
to make ci/cd workflows more visible and easier to interact with, it
is worth considering to instead expose those via chat bots, using a
methodology known as *chatops*. while this won't give you the same
trackability as gitops, its ease of use and practicality is hard to
beat.

for alembic specifically, chatops can help team members keep up with
changes to the source of truth, control whether those changes are
applied or not, and manage who can approve them. in contrast to
gitops, which constitutes a whole ci/cd pipeline, chatops instead
hooks into your existing infrastructure. the central idea of the setup
is to have ci periodically run a special tool that can invoke both
`alembic plan` and `alembic apply` against your system. if something
changes, the tool will post a message with the proposed diff to a
channel on your team chat (only slack is supported right
now). approved people with access to the channel can then approve or
reject the changes.

here's a short video showing how this feature works in practice:

VIDEO

## side by side comparison

lets summarize the key similaritites and differences between gitops
and chatops when it comes to alembic:

1. both techniques makes planned changes to the system visible, before
   they are applied. this is one of the main powers of alembic!
2. if you often need to change your *model* and how the source of
   truth is imported, gitops will make that easier and safer due to
   its trackability and reliance on code review. chatops is better
   suited for a system with a stable design that primarily needs to
   propagate changes of the *data* on a regular basis.
3. gitops require that you use git and gitlab, chatops does not.
4. both setups let you decide who has the authority to apply changes.

in the end, only you know your team and how it operates. does the bulk
of your work happen in merge requests or in chat discussion? alembic
should probably exist where the rest of the action is.

now, if you do decide that chatops is the right tool for your team
&mdash; please read on! the rest of this article will be a tutorial on
how to get started.

## setting up chatops

to be able to follow along, you need a working alembic system and a
slack server where you have the permissions to install apps. you also
need to get hold of `alembic-controller`. this is a small utility that
is part of `alembic-ops` which is currently only available to our
customers. please get in touch if this is of interest to you!

## creating the slack app

first, you need to create a slack app dedicated to alembic. go to
[api.slack.com/apps](https://api.slack.com/apps) and click "Create New
App", then choose "Starter app". give the app a suitable name and
choose which workspace it should be created for. after the review
step, choose "Create and Install". follow the instructions until you
end up on the settings page for the new app.

under the "Settings" heading on the left, go to Socket Mode and turn
this feature on. that will allow `alembic-controller` to communicate
with slack using websockets (which is currently the only method we
support).

while you're at the settings page, also make sure that Interactivity
is turned on under "Interactivity & Shortcuts".

## installation and permissions

the app will need an app-level token (starts with `xapp-...`) to
communicate back to the cli tool. make sure that there's a token under
"Basic Information" → "App Level Tokens" and that it has the scope
`connections:write`. if not, click the "Generate Token and Scopes"
button and create a new one with that scope, or modify an existing
token. copy it and keep it around for later.

also, to give local tools access to the slack api they need a bot
token. under "Features" → "OAuth & Permissions" → "Scopes", give the
bot token the `chat:write` scope if it doesn't have it already. on the
same page, install the app to the workspace. then copy the token (it
starts with `xoxb-…`) and keep it around for later.

finally, add the bot to a channel. this will allow anyone in that
channel to use the app, so make sure that you review who has access to
it.

## local setup

to make `alembic-controller` work properly, you need a config file
named `alembic-controller.yaml` in the working directory. at the very
least, it should contain the following fields:

```yaml
chatops_backend: Slack
slack_channel: "#general"
```

keep the tokens out of the file and pass them as environment variables
named `ALEMBIC_CONTROLLER_SLACK_BOT_TOKEN` and
`ALEMBIC_CONTROLLER_SLACK_APP_TOKEN`.

if alembic isn't on `PATH`, you can point to it with `cli_path`.

the optional field `slack_approvers` is used to restrict which users
can actually press the "Approve" and "Reject" buttons in the app. to
enable this, collect the member IDs of those users by opening their
profile and clicking "Copy member ID" (the ids look like
`U0123456`). then add them as a comma-separated string, e.g:

```yaml
slack_approvers: U0123456, U6543210, U7897890
```

now only those three users will be authorized to approve or reject plans
posted to the channel.

## additional settings (optional)

you can also set `approval_timeout_secs` (default 3600),
`notify_noop_plans`, `echo_plan_output` and
`slack_reconnect_attempts`. check out the readme in
`alembic-controller` for more info.

## taking it for a spin

now it's time to run the `alembic-controller` with its `plan`
subcommand. as mentioned both above and in the video, in an actual
setup you'd probably want this step to be part of a ci pipeline
scheduled to run at some time interval. doing it manually like here is
just a practical way to see if the whole thing works. here's how the
cli invocation looks when using a netbox backend:

```bash
alembic-controller plan --backend netbox --file ir.yaml
```

this requires a configured backend; for netbox, set the `NETBOX_URL`
and `NETBOX_TOKEN` environment variables.

then switch over to the slack channel and approve or reject the
plan. **warning**: approval will make actual changes to your backend.

## limitations

note that only one run per app token can wait for approval at once, so
give concurrent pipelines separate slack apps.

in a ci setup, you'd also want to handle exit codes. to resume a
stopped apply, you need both the saved plan and the journal. on a
temporary ci runner, store them somewhere that outlives the job.

## fin

we hope that was inspiring! if you're using both alembic and slack,
don't hesitate to set up an easy-to-use chatops workflow.
