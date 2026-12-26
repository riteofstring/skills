---
name: builder
description: Build and verify a deliverable such as code, a document or research. Light builds directly, then uses a fresh Astra (latest) Low checker to catch premature stops. Heavy (default) agrees on a plan before building and auditing. Fast builds first and then runs the heavy review. Use when the user invokes builder (formerly overseer) or asks for a supervised build. Use --no-skills or “Builder only” to turn off sibling skill calls for this task.
---

# Builder

Use the invocation arguments, or the conversation's current goal if there are none.
Read applicable project instructions, requirements and any experiment ledger if
present. Otherwise use the user's request and corrections as the requirements.
Cite the relevant sources in every brief.

The work can be anything systematic: code, a document or report, research, a
dataset, a batch of content, a migration. Where this skill names code-specific
steps, use them for code and the closest equivalent otherwise.

## Choose the work steps (every mode)

Resolve the mode before routing. For either light alias, start with
[Supervise’s review depth decision](../supervise/SKILL.md#choose-the-review-depth)
before selecting work steps. On an auto handoff use the assigned fast or
heavy mode and existing evidence. Never reinterpret the original light alias.

For Code Polishy `direct-only`, use the verified entrypoint and invocation
(`builder --no-skills`). Keep Builder's own reviews. Run only returned
`scriptPaths` using their absolute paths, with Python bytecode writes disabled
(`python3 -B`) to preserve the pinned tree. Ignore global example paths.
Do not auto-route or re-enter selected skills in delegated work. The host
coordinates any other explicit selections.

Outside direct-only mode, heavy and fast select relevant skills automatically
unless excluded below.

**Optional skills.** In any mode, `--no-skills`, “Builder only”, “Supervise only” or “don’t
call other skills” skips all sibling skill handoffs for this task. Apply this
before routing. Do the requested work directly, including batch checks and
polish. Keep the chosen mode’s own workers, checker and finish gate. Carry
the opt-out into delegated briefs, gate calls and resumed checklists. If the
user excludes just one skill, skip that skill when automatic selection is enabled.
Only report a Council score when Council actually ran.

Before choosing workers or starting a checklist, match the request to the
steps below. Use the host's installed skill by name, or open the linked
sibling file and follow it in the current session. Resolve paths relative to
this skill's directory. Builder coordinates the handoffs. If a required
skill or model is missing, report the affected step and continue independent
work. Use only the steps the outcome calls for.

- **Weigh an open decision or tradeoff.** When the request asks whether an
  idea, direction or tradeoff is worth pursuing—or competing options need
  independent judgment before committing to a build—use
  [Debate](../debate/SKILL.md). It is strictly read-only. If the user asked for
  a judgment rather than a build, stop with its synthesis; otherwise get the
  user's decision on any unresolved direction before building.
- **Sharpen domain terminology.** When a task, plan or review in a specialized
  field relies on vague criteria (“smoother”, “cleaner”, “more polished”) and
  Ambition is not already running, use [Lexicon](../lexicon/SKILL.md) first to
  surface the practitioner levers and checkable failure modes that actually
  change the work.
- **Set a demanding target.** When the outcome calls for a large gain, deeper
  investigation or proof, use [Ambition](../ambition/SKILL.md) in `brief`
  mode. Its subtask ends when it returns a target, constraints and decisive
  check. If the user asked for a brief only, deliver it. For a build already
  authorized, Builder uses that brief, measures the baseline and shows the
  check catches a bad case. For a performance claim, measure baseline noise.
  Record an in-scope target as a completion condition. Get the user’s decision
  before adopting a target that expands scope or changes a constraint.
- **Account for a batch.** For roughly eight or more independent items, or
  any batch needing a record per item, use [Systematic](../systematic/SKILL.md).
  Give it the actual item list or generator, criteria and evidence required.
  Run its `scripts/check_runner.py run <checklist>` in the project, carrying
  the authorized runner and its actual CLI model ID for agent items. Set
  `mode = "edit"` for edits and `read-only` for audits. Use shell items for checks a
  command can decide. Compare the item IDs in `state.json` with the requested
  population and inspect `report.md`. On failure repair the underlying issue
  and resume with `--resume <run-dir> --rerun-failed` when the other results
  remain valid. Rerun affected items if a shared input changed. A missing,
  failed or blocked work item keeps the batch open. In a report-only audit,
  accurately reporting a bad input can complete that item. For example, “migrate these
  12 endpoints” gives the worker 12 tracked items and the auditor a report
  with the result of each.
- **Meet a finish standard.** When the user wants a polished deliverable or a
  score, give [Council](../council/SKILL.md) the working result, original
  standards, requested seats and target. Use its evidence and same-round
  scores. Finish the mode’s required tests and audit before Council. Recheck
  affected behavior on its final version. Record which files
  or version it scored. Any later change to scored work requires fresh
  scores before reporting the target met. The same rule applies to Ambition
  measurements and Systematic results affected by a later edit.
- **Explain clearly.** When the task is to explain an answer, error, log,
  report or process in plain words—or the user asks to simplify output, keep
  updates easy to read, or show how something works with a quick diagram—use
  [Simple](../simple/SKILL.md). Skip Simple for routine edits without an
  explanation goal.

For a small, well-specified task, proceed directly to the selected mode.

## 0. Modes

Take the mode from the arguments (`light`, `fast` or `heavy`, or words such as "quick",
"thorough", "deep"). Default to `heavy`.

- **Heavy (default):** the full process: plan agreement before work, a
  delegated worker, tests, the audit and checkpoints. The plan is agreed
  before anything is built.
- **Fast:** build first, then tighten. A fast pass gets a working result: you
  carry out the selected work steps and skip plan agreement, tests, the audit and
  checkpoints until it works, but always check the result against the user's
  description (section 5). Then a heavy pass goes over it. The heavy pass
  skips agreement before work. Instead, the plan reviewers review the
  approach as built, and their agreed changes become the tightening plan.
  Then tests, the audit and checkpoints run as in heavy. For when a working
  version early is worth more than an agreed plan.
- **Light** runs the Supervise workflow below. Use it when the user asks for light
  mode or a single automatic finish review.

Running builder again on a task with an existing checklist continues it from
where it stopped. A checklist from an earlier version may record `medium`
(now called `fast`) or a `fast` run that stopped before its heavy pass:
continue either with the heavy pass. Sections marked *(heavy)* apply to heavy
mode and the heavy pass of fast mode.

### Light workflow

`/builder light` is an alias for [Supervise](../supervise/SKILL.md).
Use `/builder light auto` for `/supervise auto`. If still light, follow the worker and
checker steps in this session, carrying forward the
task, selected sibling steps and exclusions. End light mode after its finish
check. Sections 1–8 describe the fast and heavy workflows.

### Executable finish gate

In light mode, when a repeatable acceptance command is available, use
[the finish gate](scripts/finish_gate.py) with `--light` for steps 2–3. For a blocked
attempt with no runnable check, use the host checker to inspect the attempts. In every mode
use it when the user asks for a hard gate. After Council, use
`--verify-only` on the scored artifacts. If a required fix changes them,
get fresh scores and verify again within the task budget. Run the gate in
the project directory with the original request, constraints and authorized
worker CLI and model. Include any relevant attempts and blocker evidence in
the task brief.
For example, keep repairs in the current session by running:

```sh
python3 ~/.agents/skills/builder/scripts/finish_gate.py \
  --light --verify-only \
  --artifact src/importer.py --protect tests/test_import.py \
  --task 'Fix the last-row loss in the CSV importer' -- python3 -m unittest tests.test_import
```

If delegated CLI repairs are requested, replace `--verify-only` with the
worker’s `--runner` and `--model`. Light reviews use Codex with its default
latest Astra at low effort for the stopping check. If unavailable, the gate tries Opus (latest) via Claude,
then Neon (latest) via Antigravity. Use `--review-runner`,
`--review-model` and `--review-effort` for explicit checker overrides.
On a `--light --verify-only` recheck, pass `--skip-review-runner` once for
each automatic choice still under a quota or rate limit from this conversation.
Omit it for that runner when the limit resets, or after one skipped round
if the reset time is unknown.
Light passes `--auto-skills` to the gate only in auto mode. Pass
`--no-skills` for an explicit opt-out. Include any named
exclusions in the task brief. The gate imports shared Python helpers from
Systematic for CLI access. This does not start a Systematic checklist or agent.
For a prose-only stop check, use the same role directly in the host.

Pick the check before work. Use one that would fail for the reported defect
or an incomplete deliverable. Keep the expected answer and check outside the
worker's editable files when enforcing this in automation. The script needs
Systematic installed alongside Builder. Use the gate script from this
installed skill's directory. Pass each deliverable file or directory with
`--artifact` and each acceptance test or fixture with `--protect`. The gate
detects changes to declared paths. The reviewer receives the command result
and a bounded capture of text from declared files and directories. Larger
files are identified for direct inspection. If disk reads are unavailable,
use `--capture-bytes N` to include larger declared text inputs within the
checker’s context budget. Pass supporting source files with
`--review-input PATH` to capture and protect them too. A read-only check timeout retains its
partial output for the checker. Set `--check-timeout` separately when needed. For CI, also keep the gate and its check
under the caller's control. The script runs the command, gets a fresh review
and reruns the command on the final files. It can drive two repair rounds.
Exit 0 means both checks passed. A provider-reported Antigravity denial fails the run. A reviewer
can verify facts directly from captured files if disk access fails. Missing
essential evidence leaves the run unverified. Any later edit requires a new run. If the task has no
meaningful executable check or the required runner is unavailable, say so.
Use the ordinary independent review for qualitative work and report which
parts were judged. A caller or CI job must require the exit code to enforce
completion outside the agent's conversation.

## 1. Shared checklist

Reuse an existing checklist for this task, including one named in the arguments.
Resume against the current state: do not redo ticked items unless the work or
requirements they depended on changed; revalidate affected checkpoints. Confirm
unticked items and add missing checkpoints or stop conditions.

Otherwise write a short Markdown checklist in a suitable project location, such
as `docs/plans/<task>-checklist.md`. Follow the project's convention on committing
docs. Include the mode, the goal, the user's description of the result in their
own words, constraints and budgets, the approach (and reviewer agreement in
heavy), ordered steps with verification evidence, open decisions, next step,
stop conditions and which actions need the user. Keep detail proportional to
the task. The coordinator owns updates at decisions and checkpoints, and before
long waits. Give each agent the relevant contents and source references; do not
assume shared conversation history.

**Scope contract (every mode).** State the observable conditions for completion
and what is out of scope. Use the smallest approach that meets those conditions.
Every worker and reviewer must separate necessary corrections from optional
refinements and tie blockers to a requirement or an evidenced problem with the
requested result. Preferences, speculative future needs and unrelated cleanup
do not become requirements because a reviewer mentions them. Record optional
ideas separately; do not implement them or let them block delivery unless the
user's requested finish includes them. Check this contract before each new
work step, investigation or review cycle, including the fast pass.

## 2. Roles

| Role | Default model | Effort |
| ---- | ------------- | ------ |
| Coordinator, checker, integrator | You | Your own |
| Worker *(heavy)* | Claude Opus (latest) (fallback: GPT Astra (latest)) | Medium (Astra: high) |
| Plan reviewer *(heavy)* | GPT Astra (latest) | Medium |
| Plan reviewer *(heavy)* | Claude Fable (latest) | Medium |
| Scope reviewer *(heavy)* | Claude Opus (latest) | Medium |
| Direction reviewer *(heavy)* | GPT Astra (latest) | Medium |
| Auditor *(heavy)* | GPT Sol (latest) | Medium |

The worker does the work: the coder for code, the writer for a document, the
researcher or analyst otherwise. In the fast pass you are the worker: handoffs
lose the user's intent. Delegate in the fast pass only when the user asks or
the work splits cleanly, and then brief as in section 4 with "no tests, no
reviews".

Honor explicit user overrides throughout. Before delegation, discover the models,
settings and delegation mechanisms the runtime supports, and resolve these roles
to the latest available version of each model family. Do not assume particular tools, provider IDs or accounts. If a
required model, setting or capability is unavailable, report the mismatch and ask
how to proceed before dependent work; never substitute silently. Every reviewer
is a fresh agent, separate from the coordinator even when it uses the same
model, and never a fork that inherits the coordinator's context.

The worker's fallback to GPT Astra (latest) at high effort is pre-approved when Opus (latest)
at medium effort is unavailable; state which one was used in the checklist and
the first update.

## 3. Agreement before work *(heavy)*

1. Write the simplest viable approach in the checklist, asking the worker for a
   proposal if useful. In fast mode, describe the approach as built instead,
   with any changes you propose.
2. Give the same proposal to both plan reviewers separately, read-only. Each
   answers with evidence and `AGREED: <conclusions>` or `DISAGREE: <blocking point>`.
   Optional suggestions do not prevent agreement. Keep the tightening plan in
   fast mode within the original scope; working output is not an invitation
   to redesign it.
3. Resolve objections against the source. Start each review round with fresh
   tasks carrying the original request, current proposal, evidence, prior
   responses and unresolved findings. Reviewers concede only to evidence, never
   to finish sooner. Both must explicitly agree to the same current proposal.
4. Record their shared conclusions in the checklist. No work starts before
   this. Material changes to scope or approach require renewed agreement.

After three rounds without agreement, stop and put the disputed point to the
user with a recommendation.

## 4. The work

When Systematic was selected at intake, execute the batch step through its runner. Carry its per-item report into section 5.

Time-box each step. Commit at milestones where commits are allowed; never push.

Before a detour, identify which completion condition it serves, what evidence
would resolve the question, and when to stop investigating. Skip investigations
that cannot change a required decision. Workers report newly discovered work
outside their brief instead of expanding their assignment or delegating it.

When delegating, brief the worker narrowly: goal, requirements, the user's
description verbatim, inputs (the files, for code), constraints, what is ruled
out, what to report, and a time box (default 2 hours). Specify the workspace and
output locations, and ensure the agent can access its inputs. Keep the output to
one coherent, reviewable unit, such as one commit or small series for code. No
pushing, publishing or sending anywhere. Keep new work separate from accepted
work where comparison matters. Do not assign concurrent edits to the same files.

## 5. Check the output

Give the auditor the evidence from the selected work steps. For Systematic,
include `report.md` and `state.json`. For Ambition, include the acceptance target. Once the audit passes, run
any selected Council step and verify the scored version.

Every report, including your own, is a claim. Before accepting a result, in
every mode:

- Read the output yourself (the diff, document or data) and look for scope
  beyond the brief, and for new mechanisms where a fix would do.
- Check it against the user's own description. Output that passes its checks
  but does something else is a failure.
- Open the evidence yourself, such as logs, numbers, sources or screenshots.
- Keep the work inside any budget in the requirements (lines, words, cost,
  time); report the figure.
- When the work has a visible or interactive side, look at it and use it:
  screenshots, screen recordings, browser or device control, or computer use,
  whichever the harness offers. Ask any worker and auditor to do the same and
  include what they captured. Use test or sandbox copies, not the user's live
  accounts. If something can't be seen or driven here, say it wasn't checked.

Then the checks for its kind. During the fast pass, run only what shows the
result works (start the app, open the document), and leave test suites and
gates for the heavy pass.

- **Code:** run the narrowest useful tests yourself. Check behavior from
  screenshots or a recording of the real build on the target hardware. Look at
  any UI before giving the owner a link. For performance, measure on real
  hardware and include the simplest arm; never take performance numbers from a
  development host when the requirements name other hardware.
- **Documents and research:** spot-check claims against their sources, and
  confirm that cited sources exist and say what is claimed.
- **Data and content batches:** check counts, formats and a sample across the
  whole range, not just the first items. Run any validator the project has.

Fix failures before moving on.

**Audit** *(heavy)*. After your own checks pass, give the auditor the brief, the
output (or the diff, for changes) and the requirements, as a fresh read-only
task. It digs through the output and what it touches, looking for:

- **Code:** correctness, edge cases, error handling, security, tests that don't
  test what they claim, and dead or duplicated code.
- **Documents and research:** unsupported or wrong claims, missing sources,
  contradictions and gaps against the requirements.
- **Data and content:** errors, inconsistencies, duplicates and items that
  break the stated rules.

It must not edit, commit, or run anything that changes state. Each finding
gives its location (file and line, section, or record), the evidence and its
severity. Its findings are claims too: confirm each one before acting, and
record rejected ones with the reason in the checklist.

Send failures and confirmed necessary corrections back to the worker as a new
task with the findings attached. After fixes, recheck those findings and
plausible regressions; repeat a broader audit only when changes or new evidence
justify it. Do not reopen rejected findings without new evidence, changed
requirements or a regression. Once completion conditions and the mode's
required checks are satisfied, finish rather than start optional cleanup.

## 6. Supervision

Measure progress by completed requirements, resolved defects or evidence that
settles a necessary decision, not activity, new suggestions or passing time.
Before another work/review cycle, record its expected concrete benefit. After
two consecutive cycles without meaningful progress, stop the affected loop
and report the remaining blockers with a recommendation; do not launch another
cycle until the user chooses a bounded next step. Do not call unresolved
required work complete. User budgets take precedence over step time boxes.

Stop after 30 minutes without progress on the real goal, yours or an agent's,
and tell the user. Retain task handles, workspace and output locations in the
checklist. Check delegated work using the runtime's status or notification
facilities and a timer where supported. Stop any agent looping on tooling after
two restarts. Use actual task cancellation; a wait timeout is not cancellation.
Confirm work has stopped and record and inspect partial changes before retrying
or accepting them. Preserve user and accepted work. If monitoring or
cancellation cannot be enforced, disclose the limitation before starting
unattended work.

## 7. Checkpoints *(heavy)*

Run both checks after agreement, after each work result, and whenever work has
gone about two hours or a surprise changes the plan. Run them read-only, as
fresh tasks separate from the coordinator.

**Scope check.** Give the scope reviewer the checklist, requirements and a short
factual status, not your conclusions. Ask whether the work is off track, whether
scope has expanded beyond the goal, and whether anyone is obsessing over the wrong
thing. Ask what it would stop doing. Limit it to 25 lines.

**Direction check.** Give the direction reviewer accessible conversation history,
the checklist and the requirements. If history is unavailable, provide a faithful
summary of the user's requests, corrections and decisions, labeled as a summary
with any gaps disclosed. Ask whether the conversation is heading the right way,
what the user asked for that has been dropped, what has been overclaimed, and
whether a simpler route exists. Limit it to 25 lines.

Read both yourself. Act on what you accept and record what you reject and why in
the checklist. If either finds real drift, stop and tell the user.

## 8. Reporting and finishing

Keep updates short and outcome-first. Say plainly what was measured, inferred or
untested, and correct earlier mistakes openly. Record tried approaches, with
their commits where applicable, in the project's existing ledger, or otherwise
in the checklist. Never push, publish, send or merge without explicit owner
approval. Finish by ticking only verified completed items and stating what is
done, what failed and what the user must decide. If a `fast` run stops before
its heavy pass, say what was skipped.

Record any requested polish or target score in the checklist and use the
work steps chosen at intake. Report the final checked result.

**How to word it.** Write for a busy reader who will act after one read. Use short, simple sentences and plain words. Lead with the outcome. Then list each decision the user must make: the options, and for each one what it means for them, for and against, with your recommendation. Leave out process detail unless they ask. Give each part its own short heading so the reader can scan it, for example **Outcome**, **Decisions**, **Details**. When a picture explains it faster, such as a score trend, a status breakdown or a before-and-after, show one: use the host app's way to show a chart or image if it has one, and otherwise a small table or a plain-text bar chart. This applies to every update, not just the last one.
