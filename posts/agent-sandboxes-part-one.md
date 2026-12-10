---
title: "agent sandboxes, part one: the design"
date: 2026-12-10
author: "Veit Heller"
slug: agent-sandboxes-design
tags: [security, ai, agents]
summary: "in this post, we look at how to design an agent sandbox, and practices for production.<br/>`--new-session --unshare-net --cap-drop ALL`"
description: "how to design secure agent sandboxes for production: kernel isolation, seccomp, filesystem permissions, network egress, credentials, and tenant separation."
"links?": true
links:
    - label: owasp aisvs
      url: https://github.com/OWASP/AISVS
    - label: sandbox-runtime
      url: https://github.com/anthropic-experimental/sandbox-runtime
    - label: codex
      url: https://github.com/openai/codex
    - label: e2b
      url: https://github.com/e2b-dev/infra
    - label: agent-sandbox
      url: https://github.com/kubernetes-sigs/agent-sandbox
---

this year we helped conceptualize, build, and later review three products that
run llm agents in production: an agent platform whose agents get a shell, a
javascript tool and a browser, a chat assistant with a coding sandbox per
conversation, and an ide with a per-project sandbox. all had put real work into
their sandboxes, and all took the
implications of having an agent controlled by someone else run on their infra
seriously.

this post is about what we learned from that work. how to design one, the
practices that worked in production, the things we thought about for the first
time.

## a threat model

the code in an agent sandbox was written, or at least steered, by whoever got
text into the model’s context. that might be the user, a web page, or a
document (or any file) the agent read on the user’s behalf.

as a consequence, a sandbox usually protects three things: the platform, other
tenants, and the user from their own agent. the first two are a container
problem, and they exist in various domains outside of agentic engineering. the
third is a newer vector; it means that the user needs to be protected from their
own actions, and egress is more suspect than it usually has been historically.

all of the below assumes that the application around the sandbox already has
rbac, file access and tenant separation under control. the sandbox builds on
those, it doesn’t replace them. if you’re not sure you do, feel free to call us,
wink wink.

## what is the agent for?

owasp’s [ai security verification standard](https://github.com/OWASP/AISVS)
asks, at its lowest level, that “each tool/plugin executes in a least-privilege
sandbox or is otherwise isolated from model operations”[^1]. it doesn’t say
what the least privilege is, and i don’t think it can, because that depends on
a question only context can answer: what should the agent be able to do?

consider an agent that does one small job inside a larger workflow, say
converting a file someone uploaded. nothing of the user’s is in its sandbox
unless we put it there. so we can start from nothing and add the input files
and one directory to write to. no other permissions are necessary.

now take a coding agent that is a developer’s daily driver. it works in their
real checkout with their toolchain, and it needs package registries and git.
here we start from the user’s machine and take things away. the user is
hopefully there, so when the sandbox says no, the agent can ask[^2].

a hosted coding sandbox (something you might get in a web chat) sits
somewhere between those two. it has a workspace that lasts as long as the
conversation, but the user’s files live somewhere else. it might need to access
them from the start, or later on. it might need to write and execute code and
read and write files, or it might not.

i don’t think any of these is necessarily the more secure design. they sit at
different boundaries, and those boundaries are defined by the product.

in the rest of this post, we go through the parts of a sandbox. we will talk
about what each one is there for and what the options are given a set of
constraints.

i personally have most experience designing and verifying hosted coding
sandboxes, though [gt4llm](https://github.com/feenkcom/gt4llm/) was more on
the daily driver side (but make it weird).

to supplement with more real world implementations, i also lean on
[sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime)
(the runtime behind claude code’s sandbox),
[codex](https://github.com/openai/codex), and kubernetes’
[agent-sandbox](https://agent-sandbox.sigs.k8s.io/), since i could read all of
them[^3].

## how much kernel

the first decision we have to make is the agent’s platform. the options mostly
differ in how much of the host kernel a command gets to talk to, and things are
still pretty cut-and-dry.

with plain linux namespaces, which is what [bubblewrap](https://github.com/containers/bubblewrap/)
sets up, a command gets its own view of the file system, the process tree and
the network, but its system calls still go to the host kernel.

[gvisor](https://github.com/google/gvisor/) puts a kernel written in go in
between, which implements the linux system call interface itself and only makes
a small number of calls to the host.

a micro-vm like [firecracker](https://github.com/firecracker-microvm/firecracker)
gives the command a kernel of its own. you pay for each step in start-up time
and in things that don’t work.

### daily drivers

the daily drivers use namespaces (and
[seatbelt/sandbox](https://chromium.googlesource.com/chromium/src/+/HEAD/sandbox/mac/seatbelt_sandbox_design.md)
on macos). sandbox-runtime and codex both wrap every command in bubblewrap, and
the flags they share make for a decent baseline:

```
bwrap --new-session --die-with-parent \
      --unshare-user --unshare-pid --unshare-net \
      --cap-drop ALL \
      ...
```

i think namespaces are the right call there. the machine and its kernel
belong to one user, and the sandbox wraps every single command, so it has to
start instantly.

### hosted sandboxes

hosted sandboxes, on the other hand, share nodes between customers, and there i
wouldn’t want the host kernel to be the only thing between two of them. aisvs
goes further at its highest level and says that keeping tenants apart on shared
compute “typically requires hardware partitioning, confidential computing, or
dedicated per-tenant compute allocation” (5.3.2), though ymmv depending on
confidentiality and type of compute.

[e2b](https://github.com/e2b-dev/infra) runs one firecracker vm per sandbox. on
kubernetes the usual route is a runtime class for gvisor or [kata](https://katacontainers.io/),
and the agent-sandbox project is very clear on who is responsible here: “Agent
Sandbox itself does not implement isolation but supports configuring these
runtimes.”

whichever you pick, pin it. i’ve literally seen a gvisor update break every
shell call in a sandbox, because the shell ran in a jail that needed user
namespaces and the new release didn’t hand them out anymore. letting a
release sit in development for a week before production gets it is cheap.
velocity can be more expensive on mission-critical components.

### the less-trodden path

there is also an option with no kernel in it at all. for an agent that only
has to compute something, an embedded interpreter like
[quickjs](https://bellard.org/quickjs/) comes just with the language runtime,
so there is no file system and no network unless the host registers one[^4].
the daily driver has no use for it, of course, because running the user’s
tools is its job description, but a hosted or specialized agent might have a use
for it!

## system calls

namespaces leave the system call surface alone, and this year showed why that
can be hairy. copy fail
([CVE-2026-31431](https://nvd.nist.gov/vuln/detail/cve-2026-31431)) went
through the kernel’s crypto socket interface, dirty frag
([CVE-2026-43284](https://nvd.nist.gov/vuln/detail/cve-2026-43284) and
[CVE-2026-43500](https://nvd.nist.gov/vuln/detail/cve-2026-43500)) through the
ipsec and rxrpc modules. both almost ruined my day earlier this year.

as far as i can tell, neither needs anything the flags above have under control.
one half of dirty frag even starts by creating a user namespace, which a command
inside bubblewrap can usually still do (unless `--disable-userns` is set
explicitly).

without a seccomp filter in the sandbox, the fix goes on the host, after you’ve
read the advisory, and you learn something new about the kernel (ask me how i
know). it might look something like this (adjust for `rxrpc` usage etc., and
read the advisory yourself first):

```
blacklist algif_aead
install algif_aead /bin/false
blacklist esp4
install esp4 /bin/false
```

with a filter, depending on how much control you have over the workload, you
can either deny the few things you know you don’t want, or allow only what it
really needs.

the daily drivers deny, and interestingly both block `io_uring` outright. i
even found [this comment in sandbox-runtime](https://github.com/anthropic-experimental/sandbox-runtime/blob/0bbebed0aa9a8e628dc4df8bc30293550a1988eb/vendor/seccomp-src/seccomp-unix-block.c#L232-L237):

```c
/* Block io_uring entirely. IORING_OP_SOCKET (Linux 5.19+) creates sockets
 * in kernel context without going through the socket() syscall, bypassing
 * the rules above. seccomp cannot inspect io_uring SQEs (they live in a
 * shared-memory ring), so the only safe option is to deny ring creation
 * and use. Blocking all three syscalls also covers the case of an
 * inherited ring fd. */
```

i don’t think an allowlist is realistic for a daily driver, because nobody
knows what the developer will run. but for a small-task or specialized sandbox
with a fixed set of tools it’s totally worth the money, and that’s where i’d
spend the effort to understand the workload’s shape and required boundary
access quite well.

## files

files are fun, because they are both a potential target for exfiltration and a
potential attack vector through data poisoning/injections.

at the small-task end, the list of mounts is enough of a policy. inputs are
copied in and mounted read-only, there is one writable directory for outputs
and a tmpfs for `/tmp`, and every call gets a fresh sandbox. if the command
exits cleanly, the output directory is preserved, otherwise it’s destroyed.

a hosted coding sandbox often can’t do that, since the workspace might have to
survive between turns. then you have to decide what can go (the agent’s home
directory, `/tmp`, stray processes) and reset just that on every run, if
possible. you might be able to control what files that sandbox has access to,
and inject only the bare minimum. if you want to be really fancy, add a tool
that the agent can request additional file access with, and the user has to sign
off on it.

the daily driver goes the other way. codex lets a command read the whole disk
and write to the working directory and the temp directories.
sandbox-runtime also allows reads everywhere by default, and lets you deny
regions such as `~/.ssh`.

that sounds loose because it is, but an agent that can’t read your toolchain
can’t build your project, much less commit and push.

the more interesting decision is what stays read-only inside the writable
directory. these are files that something will run or load later, outside the
sandbox.

this is [sandbox-runtime’s list](https://github.com/anthropic-experimental/sandbox-runtime/blob/0bbebed0aa9a8e628dc4df8bc30293550a1988eb/src/sandbox/sandbox-utils.ts#L21-L31):

```ts
export const DANGEROUS_FILES = [
  '.gitconfig',
  '.gitmodules',
  '.bashrc',
  '.bash_profile',
  '.zshrc',
  '.zprofile',
  '.profile',
  '.ripgreprc',
  '.mcp.json',
] as const
```

`.git/hooks`, `.git/config` and the editor and agent configuration directories
get the same treatment. codex protects `.git`, `.codex`, `.agents` and `.aws`
under every writable root, the last one because “AWS profiles can select
credential helpers that the application executes”[^5]. it’s funny that aws gets
special treatment here, but somewhat unsurprising. the footguns abound.

## the network

how much network a sandbox gets is, in my experience, where the products differ
most based on their context. i know of four answers that can be true.

- **none.** the agent that converts files doesn’t need a network. it runs
  parsers over files from strangers, all of which have bugs, ffi access,
  off-by-one errors, and spec misunderstandings that come with the territory.
  without a network interface a bug there is contained to its play pen.
- **one destination.** the hosted coding sandbox has to reach the model. a
  network policy outside the pod allows the model gateway and drops the rest.
  i’d also take away dns: point the resolver at an address where nothing
  answers and pin the gateway’s name in `/etc/hosts`. a dns query is egress
  too, since a command can put file contents into its query and play other
  silly buggers.
- **an allowlist.** the daily driver needs registries and git, and to
  occasionally try to hack the world through artifactory. sandbox-runtime
  removes the network namespace and routes everything through proxies on the
  host that only let listed domains through. codex ships with the network off
  and an optional proxy, and it annoys me every time it needs to poke at
  anything, which is a good thing.
- **open, minus internal.** general-purpose hosted sandboxes allow the public
  internet and deny private ranges, loopback and link-local addresses, which
  include the cloud metadata service. e2b’s sdk says “If `allowOut` is not
  specified, all outbound traffic is allowed”, and agent-sandbox’s default
  template does too. they sell running arbitrary code, including `pip install`.

note that none of them is **access everything**.

the allowlist has limits. don’t take my word for it, listen to the devs.
sandbox-runtime’s readme: “allowing `github.com` lets a process push to any
repository.” codex’s: “DNS rebinding is hard to fully prevent without pinning
the resolved IP(s) all the way down to the transport layer”.

takeaway: whatever enforces the rule should also resolve names.

## credentials

it should surprise no one that credentials are messy.

in hosted agents, the easy way is an empty environment, with things added
back by hand and only if strictly necessary and assumed breached-by-default.
for instance, if the agent has to call a model, i’d give it a temporary key
for a gateway instead of the provider’s. good for an hour, with a spending
cap, for one model, never on disk, maybe scrubbed in the output (but never
underestimate the power of a good old base64). a leak is then worth an hour
of one model at most, if the model gateway is even reachable from anywhere
else (which it should not be, probably?).

the daily drivers, on the other hand, inherit the user’s environment.
sandbox-runtime passes it on by default, and codex has a filter for
variables with `KEY`, `SECRET` or `TOKEN` in their name that ships switched
off. i think this is mostly theater anyway, and the agent is often supposed to
run `git push`, and that needs credentials.

sandbox-runtime has an option i like a lot, though: the sandbox only sees a
placeholder, and the proxy on the host swaps in the real value on the way out,
only towards the hosts it belongs to. that way, the agent can use a credential
it can’t read. it’s elegant, but it only works if the proxy terminates tls,
so the sandbox has to trust the proxy’s own certificate authority, and clients
that pin certificates or bring client certificates break.

as i read it, that is also the only one of these that satisfies aisvs 9.5.4
once the agent has a shell and needs a credential of any kind. it wants
credentials “not exposed within the model’s observable context”, and a shell
can always just run `env` and catch you with your pants down.

## limits

limits are there so that one run can’t starve the host, the other tenants, or
the budget. aisvs asks for both kinds at its lowest level: “per-tool quotas and
timeouts (e.g., CPU, memory, disk, egress, and execution time)” (9.1.1), and
budgets per execution for “max recursion depth, token use, and monetary spend”
(9.1.2).

for the small-task agent this is cheap, because every call gets a fresh sandbox
that can simply be killed. a timeout and `ulimit`s on file size and the number
of processes go a long way. aggregate resource limits need a cgroup, which
bubblewrap doesn’t set up for you, so ymmv.

the daily drivers barely bother. codex stops a command after ten seconds by
default and caps its output, and as far as i can tell that’s about it. the
machine belongs to the user, who can hopefully press ctrl-c before it’s too
late. worst case scenario, you have builtin local hands to power cycle.

a hosted sandbox needs the whole set, since the node is shared: cpu and memory
from the pod spec or the size of the vm, a size limit on the workspace and on
`/tmp`, and one task at a time per sandbox. the limit that is new with agents is
money and tokens. a run can burn tokens in a loop without using any cpu to speak
of, so i’d put a spending cap on the run as well as on the key. that way, even
if the key leaks, you still don’t wake up to a gigantic bill from your favorite
frontier lab.

## whose sandbox is it?

this one only exists at the hosted end. pods that start when a user shows up
are slow, so sandboxes tend to come from a pool that is started ahead of time,
and a pooled pod can’t know whom it will serve. one way out is that the first
caller with a token sets it, and the pod refuses every other token until it
dies. if you can live with the start-up time, a pod per user that knows its
tenant from the beginning is simpler. if you have an extremely lightweight
environment, you might be able to get by with truly ephemeral sandboxes, and it
will definitely let you rest more easily.

on the rbac side of things, i think the agent itself shouldn’t have an identity
at all. when it wants one of the user’s files, it calls a tool that does its
work outside the sandbox, as the signed-in user. aisvs actually has a
requirement for exactly this, that “the policy decision point for agent
authorization is isolated from the agent’s execution environment” (5.2.5).

## fin

none of these parts were invented for agents, and many should be standard for
a variety of hosted workloads. namespaces, seccomp, network policies, and
short-lived keys have all been around for a while, we just use them differently
now that the workload is often even more non-deterministic than usual.

anyway, that’s all i have for today. part two will be about the gotchas, and
what i learned reviewing sandboxes like these. see you then!

[^1]: aisvs 1.0, requirement 9.3.1. its glossary says a sandbox restricts
“filesystem access, network egress, and system call permissions”, which is
more or less the table of contents of this post.
[^2]: codex makes this part of the tool. a command can ask to run outside the
sandbox, and has to bring a `justification`, described in the source as a
“User-facing approval question”. this also means a misaligned model can bullshit
you.
[^3]: all read from source throughout 2026, along with e2b. if you read this
much later than when this will be published, things will likely have moved.
[^4]: it has its own ways to fail, mind. if the host only stops waiting for a
script when the timeout hits, `while (true) {}` keeps a thread busy until the
process restarts. the engine has to check a deadline itself, and it needs a
memory limit. i’ll take a dos over an exfiltration or a breakout anytime,
though.
[^5]: the sandbox is one of those files, too. sandbox-runtime’s readme warns
that a copy installed inside a writable project “can be rewritten by a
sandboxed command, and the next `srt` there runs the result unsandboxed.”
