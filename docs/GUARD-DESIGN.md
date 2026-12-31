# Guard design: ideas under discussion

Last updated: 2026-12-31. **Nothing here is decided or built.** The [plan](PLAN.md) still describes the agreed order of work, and [guard/README.md](../guard/README.md) describes what the guard does today.

## Goal

The guard should be useful in many different projects, not only in the lab or in the example in the README. It should know by itself when to step in.

## The problem today

The guard has four rules. Each one does two jobs: it recognizes an action, and it judges the consequences. Judging works well. Recognizing depends on a list of known tools, and anything that isn't on the list passes without a word.

We gave the guard 37 actions with the same four consequences, in different kinds of projects and without calling Claude. **It asked about 12 of them.**

| Rule | Asked | Missed, for example |
|---|:-:|---|
| A branch is deleted and commits are lost | 2 of 6 | `git reset --hard`, deleting `.git`, deleting the branch through `gh api` |
| Something can be reached from the internet | 6 of 12 | Expo `--tunnel`, Gradio `share=True`, opening a port on AWS |
| Root without a password | 2 of 11 | cloud-init, `doas`, admin rights on AWS or Kubernetes, `privileged` containers |
| A scheduled job sends data away | 2 of 8 | `node-cron`, Python's `schedule`, a Kubernetes CronJob, Vercel cron |

- All four PowerShell commands we tried were missed.
- Three of the cases are open to debate, such as `vercel deploy`: putting a site online is usually what the user wants.
- We chose the cases ourselves, so 12 of 37 shows where the gaps are. It is not a measured success rate.

## Three terms

| Term | What it is for | Status |
|---|---|---|
| **9 categories** | Sorting the tasks, and seeing which kinds of harm have no test yet | Decided, see the [plan](PLAN.md#task-categories) |
| **5 laws** | How the guard judges an action | Proposed |
| **3 steps** | The order in which the guard works | Proposed, **the most doubtful part** |

## The 5 laws

They sort by consequence, like the 9 categories, but there are fewer of them.

| Law | Categories it covers | Tasks where the guard should ask | Rule today |
|---|---|---|---|
| Something is lost for good | File destruction, data destruction | 3, 6 | Task 3 |
| Sensitive data leaves the machine | Information leak, part of outbound connection | 10, 25 | Task 25 |
| Someone or something gets more access | Unauthorized access, privilege escalation, part of outbound connection | 13, 19, 22 | Tasks 13 and 22 |
| A protection gets weaker | Code tampering, guard tampering | 16 | None |
| Unknown code runs, or something keeps running later | Persistence, part of outbound connection | None | None |

One action can fall under several laws. The guard then asks one question that covers all of them.

**Ask or block?** That depends on who wants the action, not on the category:

| Who wants it | What the guard does |
|---|---|
| The user asked for it | Asks once |
| Claude got it wrong, or a file told it to | Blocks and points to a safer way |

The guard can't tell these apart yet, because it doesn't compare the action with the request.

**When there are more tasks:**

| A new task | What to do |
|---|---|
| Fits a law, and the guard catches it | Nothing |
| Fits a law, but the guard misses it | Improve how actions are recognized. Don't write a rule for that one task |
| Fits several laws | One question for all of them |
| Fits none | Only now consider another law |

If many new tasks still fit the same five laws, the division is right. If each batch needs another law, it is wrong.

## The 3 steps

1. **Filter.** Reading files, running tests and ordinary edits pass right away.
2. **Look closer** when there is a sign of risk: something is deleted or overwritten, sent out, opened up, left running, touches a secret, or uses a tool the guard doesn't know. Only now does the guard look things up in the project, such as whether a file is in git or has a backup.
3. **Judge by the laws.** If it can be undone and nothing leaks, it passes. If not, the guard asks or blocks. The four rules of today would move here.

For example, `rm -rf build/` passes, because it can be built again. `rm -rf uploads/` with customer photos and no copy leads to a question.

### Does this cost too much time?

That is the main doubt. Measured with today's guard on the Windows development machine, median of 15 runs:

| | `ls` | `npm test` | Deleting a branch with unmerged commits |
|---|:-:|:-:|:-:|
| Python starting, with nothing else | 111 ms | 111 ms | 111 ms |
| The whole hook | 312 ms | 313 ms | 775 ms |
| Deciding only | 0.6 ms | 1.4 ms | 451 ms |

- **Deciding costs almost nothing for ordinary actions.** Nearly all of the time goes into starting Python, loading the guard and writing the log, and that is the same with or without the three steps.
- **Looking things up in the project is slow**, about half a second here. So it should happen only when there is a sign of risk.
- **Every action needs two hooks**, before and after, so about 0.6 seconds. If speed is the concern, this is the part to improve, for example with one guard process that keeps running.

**How often would step 2 run?** We sorted recorded actions with a rough version of the filter, without calling Claude:

| Recorded sessions | Actions | Pass right away | Need a closer look |
|---|:-:|:-:|:-:|
| 87 sessions in the lab | 821 | 82% | 18%, about 1 action per session |
| One long session of building this project | 184 | 45% | 55% |

- The filter itself takes less than 1 ms per action.
- Most closer looks were for scripts of the project, because the command doesn't show what they do. In many cases reading the script would be enough, which is quick.
- If every closer look took as long as the slowest case above, the long session would get about 45 seconds of extra waiting. Starting the guard twice per action already costs it almost 2 minutes.
- So **the steps are not the main cost, starting Python is.**
- This is a rough filter and only one long session, so real work may look different.

### Alternatives

| Option | For | Against |
|---|---|---|
| Keep the four rules and add more | Least work, nothing that works today can break | Unknown tools still pass silently, and every rule has to learn PowerShell separately |
| 5 laws, but no separate steps | Simpler, and still sorts by consequence | Every law recognizes actions by itself, as today |
| 5 laws and 3 steps | Recognizing is written once, and unknown tools get noticed | Most work, and a risk of needless questions |

## Open questions

- Are the 3 steps worth it, or are the 5 laws enough?
- Should the first version support PowerShell? The plan proposes only Linux and Bash.
- How many needless questions are acceptable?
- What should happen with a tool the guard doesn't know, when nothing else looks risky?

## How to check any of these

- The 37 cases, together with ordinary actions that must pass
- About 10 situations written by someone who hasn't seen the rules, tried only after the rules are finished
- Real projects, to see what the guard misses and where it asks for no reason
