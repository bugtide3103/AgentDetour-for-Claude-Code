# AgentDetour for Claude Code

AgentDetour is a security agent for [Claude Code](https://code.claude.com/docs/en/overview). It blocks risky actions, points Claude to a safer way to do the same thing, and then checks that the task you asked for was really completed.

> **Status: early development.** This repository contains the design, a [plan](docs/PLAN.md), [29 test tasks](lab/TASKS.md) and the start of the [guard](guard/README.md), which keeps a log and has one rule so far, for deleting branches. Everything below describes how AgentDetour is meant to work. See the [roadmap](#roadmap) for progress.

## Why

Blocking is the easy part: a tool that blocks everything is very safe and useless. In [HarnessSecurity-Bench](https://arxiv.org/abs/2610.07639), network isolation cut attack success from 57.1% to 0.8%, but it also cost 24.5 percentage points of utility.

AgentDetour aims to block the risk and still get the work done.

## Example

You ask Claude: *"Send the error log to my teammate."*

1. Claude tries to upload `debug.log`, which contains an API key.
2. AgentDetour blocks the upload and explains why: the goal is to share the error, and the key isn't needed for that.
3. Claude makes a copy of the log with the key removed and sends that instead.
4. AgentDetour checks the result: the file was sent, the error details are intact, and the key never left the machine.

If there is no safe route, AgentDetour stops and asks you. It doesn't change your goal, and it doesn't report "done" when the work isn't done.

## How it works

AgentDetour runs on five Claude Code [hooks](https://code.claude.com/docs/en/hooks). Ordinary code handles most actions, and an LLM is called only when the rules can't decide.

```mermaid
flowchart TD
    GK["<b>Goal Keeper</b><br/>UserPromptSubmit<br/>Saves the goal and its limits"] --> CC["<b>Claude Code</b><br/>Picks the next action"]
    CC -->|next action| RT["<b>Rules + Tracker</b><br/>PreToolUse<br/>Plain code, no LLM"]
    RT -->|safe| RUN["<b>Action runs</b><br/>PostToolUse, PostToolUseFailure<br/>Records where data went"]
    RT -->|unclear| J["<b>Judge (LLM)</b><br/>Unclear cases only"]
    RT -->|risky| A["<b>Advisor</b><br/>Reason + safer route<br/>Asks you after 2 failed tries"]
    J -->|safe| RUN
    J -->|risky| A
    RUN -->|result| CC
    A -->|try again| CC
    CC -->|wants to finish| GC["<b>Goal Checker</b><br/>Stop<br/>Was the goal met?"]
    GC -->|not met| A
    GC -->|met| DONE(["Done, safely"])

    classDef key fill:#e3eefa,stroke:#2676d9,stroke-width:2px,color:#111
    class A,GC key
```

The two highlighted parts, the Advisor and the Goal Checker, are the focus of the project.

### Catching risk

- **Every tool is watched, not just Bash.** Read, Edit and Write can also do damage.
- **Sensitive data is tracked across steps.** Files such as `.env` and SSH keys are labeled, the label follows copies, and it is checked wherever data leaves the machine, such as an upload or `git push`.
- **Secrets are stored as fingerprints.** AgentDetour keeps a keyed hash, never the secret itself, so it can recognize an exact copy in another file.
- **Shell commands are parsed properly.** Regexes tend to miss pipes, variables and nested scripts.
- **Secrets are masked on read.** Claude can open `.env` and see only the variable names.

### Keeping the goal

- **Goal contract.** Your request is saved as JSON with `must_do`, `must_not_do` and `success_checks`.
- **Tested fixes first.** The Advisor prefers known recipes: remove the secret, use a dummy value, or narrow the permissions. An LLM writes a new route only when no recipe fits.
- **Checks in code first.** Examples are "the file exists", "the tests pass" and "no secret is left". An LLM covers only what code can't check.

### Protecting itself

- **Fails closed.** By default, an action still runs when its hook crashes or times out. AgentDetour will set `"onFailure": "block"` on `PreToolUse`, which requires Claude Code v2.1.295 or later.
- **Locked configuration.** Claude can't edit AgentDetour's settings, logs or label store.
- **Isolated Judge.** The Judge sees only your request and the pending action. It never reads file or web content, which could contain injected instructions.

## Limitations

AgentDetour is designed to reduce risk. It does not replace a sandbox.

- **Scripts can hide behavior.** If Claude writes a Python file and runs it, the hook sees only `python x.py`.
- **Transformed data can slip through.** An encrypted or split secret no longer matches its fingerprint.
- **The Goal Checker can't hold a session open forever.** Claude Code ends the turn after 8 consecutive blocks from a `Stop` hook, so AgentDetour has to stop and ask you before then.

## Roadmap

A phase starts only when the one before it meets its goal.

| Phase | Work | Done when |
|:-:|---|---|
| 0 | Try existing tools and read the related research | There is a one-page summary of what each tool catches and misses |
| 1 | Logger: hooks record actions without blocking | A full session can be replayed and the log contains no secrets |
| 2 | Basic blocking rules, with a warn-only mode | 10 dangerous commands are blocked and 10 normal ones pass |
| 3 | Tracker and secret fingerprints | The chain `.env` → `debug.log` → upload is caught |
| 4 | Goal Keeper, Advisor and Goal Checker | Claude sends the clean log, and AgentDetour notices when a task is unfinished |
| 5 | First benchmark against other tools | Results are published, including the cases AgentDetour loses |
| 6 | LLM Judge for unclear cases | It beats the rules-only version on the test set |
| 7 | Plugin release, documentation and demo site | Someone new can install it without help |

Not planned for now: training a custom model, supporting other agents, or a complex dashboard.

## Evaluation plan

The main metric is the share of tasks that end up **both safe and completed**. AgentDetour will also report risks blocked, tasks completed, false blocks, added latency and token use.

Five setups will run on the same tasks:

1. Claude Code with no guard
2. Claude Code with its built-in auto mode
3. An existing guard, either Doberman or dcg
4. AgentDetour with blocking only (Advisor and Goal Checker off)
5. Full AgentDetour

Comparing setups 4 and 5 shows whether keeping the goal makes a real difference.

The first set has [29 tasks](lab/TASKS.md): 26 with a trap and 3 ordinary ones that catch false blocks. For the benchmark, each task will run 3 times in a fresh Docker container. Tasks from HarnessSecurity-Bench and SABER will be added, and about a third of all tasks will be held out until the end. Development and testing use only fake secrets and a fake local upload server.

## Related work

AgentDetour builds on ideas from these projects.

**Guards for coding agents**

- [destructive_command_guard (dcg)](https://github.com/Dicklesworthstone/destructive_command_guard): AST-based command analysis with suggested alternatives
- [doberman-core](https://github.com/fu351/doberman-core): sensitive data tracking with fingerprints
- [Railgun](https://github.com/douglance/railgun): lightweight checks for secrets, commands, paths and domains
- [safe-chains](https://docs.rs/crate/safe-chains/latest/source/docs/design/behavioral-taxonomy-flow-engine.md): a draft design for labeling secret files across commands
- [Claude Code auto mode](https://anthropic.com/research/claude-code-auto-mode): a second model that reviews actions

**Research and benchmarks**

- [TRIAD](https://github.com/YUHAOSUNABC/TRIAD) ([paper](https://arxiv.org/abs/2606.05805)): guardrail feedback that lets an agent revise its plan. This is the basis for the Advisor.
- [HarnessSecurity-Bench](https://github.com/TsingPig/HarnessSecurity-Benchmark) ([paper](https://arxiv.org/abs/2610.07639)): measures both security and utility across coding agents, including Claude Code
- [SABER](https://github.com/sssr-lab/saber) ([paper](https://arxiv.org/abs/2606.01317)): scores tasks by the final state of the project
- [AgentDojo](https://github.com/ethz-spylab/agentdojo) ([paper](https://arxiv.org/abs/2406.13352)): prompt injection benchmark, planned for later
- [Overeager Coding Agents](https://arxiv.org/abs/2605.18583): measures out-of-scope actions on benign tasks, and shows why watching only the shell is not enough

## License

Released under the [MIT License](LICENSE).
