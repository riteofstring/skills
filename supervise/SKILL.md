---
name: supervise
description: Keep the current agent on a task until it finishes or reaches a genuine blocker. Use when the user invokes supervise or wants a fresh checker to catch unfinished work, verify a conclusion or challenge an assumption. Works on tasks already in progress. Use supervise auto to select review depth and supporting skills. Also used by Builder light.
---

# Supervise

The current agent coordinates the task. In light mode it also does the work
with its existing provider, model, workspace and permissions. The checker
settings below apply to light mode.

## Choose the review depth

Plain `/supervise` and `/builder light` stay light and work directly.
Only `/supervise auto` and its alias `/builder light auto` enable automatic
selection. Resolve restrictions first, including on resume.

- `--no-skills`, “Supervise only” or “don't call other skills” disables
  escalation and optional skills. An explicit light-only request or Builder
  exclusion disables escalation. Honor individual exclusions throughout.
- For Code Polishy `direct-only`, follow the verified `entrypointPath` and
  `invocation`. Stay light, use the native checker and run only returned
  `scriptPaths`. Skip the optional Builder gate. Never load global copies,
  auto-route or restart selected skills from a worker or checker. Leave other
  explicitly selected skills to the host in their assigned phases.

In auto mode compare the original request, corrections and applicable plans
with actual progress at intake, on resume, at milestones and before stopping.
Reconsider the mode when requirements conflict, the scope proves more complex
or repeated repairs fail. Identify the decision or mismatch that matters.

- **Heavy** when remaining work needs agreement on a consequential design
  choice before implementation, such as a new app foundation, a cross-cutting
  migration or competing approaches after failed repairs.
- **Fast** when a working result exists and substantial drift from requirements
  or recurring failures call for review of the approach already built. Enter
  Builder's heavy pass directly. If a new design decision must come first,
  choose heavy instead.
- **Light** for routine work, isolated fixes and straightforward batches.
  Size alone doesn't warrant escalation. Use [Builder's work steps](../builder/SKILL.md#choose-the-work-steps-every-mode)
  for optional Debate, Lexicon, Ambition, Systematic, Council and Simple selection
  when available.
  Only the coordinator routes. Reviewers and repair agents stay on assignment.

On escalation, tell the user which mode and why. Transfer control once to
[Builder](../builder/SKILL.md) in that explicit mode. Record the mode in its
checklist with the request, sources, constraints, deferred obligations,
exclusions, completed work, evidence, failed attempts and open decisions.
Reuse valid results. Resume that workflow through completion, including
after interruptions. Builder owns further skill selection and final review.
Do not wrap it in another light check or route back to Supervise.
Respect model, budget and delegation limits. If Builder or required resources
are unavailable, continue feasible work within those limits and report the
missing review. Escalation cannot authorize a change in scope or waive a rule.

## Light workflow

Use the task from the invocation or the current conversation. For work
already underway, inspect the result, attempts and open requirements, then
continue from the first unfinished step. Choose a finish check that reflects
what the user will actually do with the result.

**Verify claims and challenge your assumptions throughout the task.** Before
stating a factual claim or using it to decide what to do next, ask “What shows
this is true? What could show I’m wrong?” Check the relevant source, input,
calculation or observed behavior. This includes progress updates, supporting
details, and claims such as “fixed,” “all items passed” or “I’m blocked.”
Reuse a check while its evidence still applies. If you cannot settle a claim,
say what you observed and what remains an assumption.

1. Carry out the work steps selected at intake. Try the result the way the user would.
   Give the checker the original request, the actual result, and access to the
   original sources behind its claims. Identify worker notes as such. For a
   research or chat answer, give the checker the original question, the draft,
   exact primary-source URLs or repository paths, and any open assumption
   that could change the answer. Use the host checker for prose-only work.
2. When you are ready to finish **or about to give up**, ask one fresh
   read-only checker: “Is there a concrete, feasible next step within this
   request that the worker stopped short of taking?” Default to **GPT Astra
   (latest) at low reasoning effort**. If that checker is unavailable, try
   **Claude Opus (latest)**, then **Gemini Neon (latest)**, in that order at
   low effort. Resolve each to the latest available version of that model family.
   Honor a requested effort throughout. An explicit checker model or runner
   pins that choice. If a provider reports a quota or rate limit, skip the
   affected checker in this conversation until its stated reset. If it gives
   no reset time, skip it for the next review round, then make it eligible again.
   Keep the worker on its own model. Report which checker ran. If it shares
   the worker’s model family, say so even when the reasoning efforts differ.
   If all eligible choices are unavailable, report the check as unverified.
   A finding, blocked task, denied tool or invalid verdict ends that
   check according to its result. Those outcomes never trigger a model swap.
3. Give it the request, deliverable paths, checks, attempts and blocker
   evidence. For a Systematic batch, include its report, state or equivalent
   per-item evidence and the worker’s conclusions. Have the checker do two things:
   - Compare every requested part with what was delivered. Could the user actually
     use the result for the stated purpose? Identify any unfinished part.
   - Check each factual claim against its evidence, including supporting details.
     For each claim that changes the answer or justifies stopping, inspect the
     original source yourself or reproduce the observation. A worker’s summary
     alone cannot verify it. Identify the source and the part that supports the
     claim. Pick the claim whose failure would most change the answer or the
     decision to stop. Try to disprove it. Describe the case you checked and
     what it establishes. Include a short source quote, a file and line at the
     inspected revision, or an observed result.
     For code, trace a relevant input through the real entry point. For
     a dashboard, read the field label and time window. For a causal claim,
     check what connects the observation to the proposed cause. If the source
     is unavailable, name the unverified claim and narrow the answer to what
     you can establish.

   If a gap remains, give the worker one specific action. Reassess auto mode before repair. If still light, take it, then recheck
   the whole request. If a claim is stronger than the evidence, gather evidence
   or narrow the claim. An honest statement of uncertainty can finish an analysis
   when the available evidence cannot settle the question. Skip optional polish.
   If the checker confirms a genuine blocker, report it.
   Allow up to two follow-up rounds by default.
4. If Council was selected at intake, run it on the working result. Verify the scored version before reporting its score.

## Running the check

Keep repairs in the current worker session by default. When a repeatable
acceptance command applies, use the installed
[Builder finish gate](../builder/SKILL.md#executable-finish-gate) with
`--light --verify-only`. Pass relevant local source files with
`--review-input PATH` so the checker can inspect them alongside the draft.
If the gate reports a checker unavailable, inspect its cited log for the
reason and any reset time. While a quota or rate limit applies, pass each affected
runner with `--skip-review-runner` for automatic fallback. For a user-pinned
checker, report it unavailable while its limit applies.
The gate returns evidence and any next action.
The current worker makes the fix and reruns the check within the two-round
budget. Use an edit-capable repair CLI only when delegated repairs were
requested. If a checker is available through the host instead of a CLI, use
the host's fresh-agent mechanism and independently run the acceptance command
on the final result. Report whether an external caller enforced the gate.

Pass `--auto-skills` for auto mode and `--no-skills` for an explicit opt-out.
Standalone Supervise uses the native checker. The optional executable gate
requires Builder and Systematic installed alongside Supervise. A missing
required checker or check leaves the result unverified.

## Finish-checker verifier (optional, T3 hosts)

In `/supervise` light mode and `/supervise auto`, when running in a host that
exposes the T3 ACP bridge (`T3_ACP_MCP_NODE`) and the user has not passed
`--no-verifier`, you may launch the bundled detached
[finish-checker verifier](scripts/verify_finish.py) at intake to catch
premature stops where the main agent forgets to run its fresh read-only checker:

```sh
python3 -B <skill-dir>/scripts/verify_finish.py --daemon --max-nudges 2
```

- Runs with **zero LLM tokens** and retries transient ACP errors with backoff.
- Exits immediately without nudging if the thread is cancelled, failed, waiting
  on user input/approval, escalated to Builder, or made no edits.
- Never nudges while an async tool call or delegated subagent is still running.
- Inspects completed tool/subagent activity after the latest edit (ignoring
  assistant prose, unrelated worker delegations, and its own `[supervise-verify]`
  nudges). If no fresh read-only checker or `finish_gate.py` ran after the last
  work step, it sends a bounded nudge (up to `--max-nudges`, default `2`) and
  exits once verified.
- Pass `--no-verifier` to skip launching it, or `--dry-run` / `--once` to
  inspect a thread without nudging.
