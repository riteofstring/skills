---
name: supervise
description: Keep the current agent on a task until it finishes or reaches a genuine blocker. Use when the user invokes supervise or wants an independent check for giving up too soon, including on work already in progress. By default the worker handles the task directly. Use supervise auto for optional sibling skills. Also used by Builder light.
---

# Supervise

The current agent is the worker. Keep its provider, model, workspace and
permissions. The model choices below apply only to the independent checker.
This workflow applies to code, research, documents and other deliverables.

Choose the routing mode before reading or invoking sibling skills.

- `/supervise` uses the current worker and the independent checker. Do the
  work directly, even when a batch, stretch goal or polish would otherwise
  trigger a sibling skill.
- `/supervise auto` permits relevant installed skills. Follow the
  [shared routing instructions](../builder/SKILL.md#choose-the-work-steps-every-mode)
  when available. The host worker selects siblings and carries their results
  into the gate. Gate reviewers and delegated repairs handle only their
  assigned checks or fixes. Use Ambition for a demanding target, Systematic for an
  auditable batch, and Council for a requested scored finish. Check that
  the selected skill and its required runners or seats are available. Use the
  current worker for feasible work if a helper is unavailable, and identify
  any required evidence or score still missing. If none fit, work directly.
- `--no-skills` or “Supervise only” takes precedence over `auto`. Honor
  named exclusions in auto mode. Carry the chosen mode through repair briefs
  and resumed work. Both modes use the same worker and independent checker.

`/builder light` and `/builder light auto` are the corresponding aliases.

Use the task from the invocation or the current conversation. For work
already underway, inspect the result, attempts and open requirements, then
continue from the first unfinished step. Choose a finish check that reflects
what the user will actually do with the result.

1. Carry out the work steps selected at intake. Try the result the way the user would. Keep the original request,
   evidence of attempts and any remaining blockers available to the checker.
2. When you are ready to finish **or about to give up**, ask one fresh
   read-only checker: “Is there a concrete, feasible next step within this
   request that the worker stopped short of taking?” Default to **GPT-6.2
   Astra at low reasoning effort**. If that checker is unavailable, try
   **Claude Opus 5.5**, then **Gemini Neon**, in that order at low effort.
   Honor a requested effort throughout. An explicit checker model or runner
   pins that choice. Keep the worker on its own model. Report which checker
   ran. If all choices are unavailable, report the check as unverified.
   A finding, blocked task, denied tool or invalid verdict ends that
   check according to its result. Those outcomes never trigger a model swap.
3. Give it the request, deliverable paths, checks, attempts and blocker
   evidence. For a Systematic batch, include its report, state or equivalent
   per-item evidence and the worker’s conclusions. Have it point to one missed requirement or untried action
   that could change the result. Skip optional polish. If it finds a next
   step, take it and check again. If it confirms a genuine blocker, report
   the blocker. Only report completion when the required outcome is evidenced.
   Allow up to two follow-up rounds by default.
4. If Council was selected at intake, run it on the working result. Verify the scored version before reporting its score.

## Running the check

Keep repairs in the current worker session by default. When a repeatable
acceptance command applies, use the installed
[Builder finish gate](../builder/SKILL.md#executable-finish-gate) with
`--light --verify-only`. The gate returns evidence and any next action.
The current worker makes the fix and reruns the check within the two-round
budget. Use an edit-capable repair CLI only when delegated repairs were
requested. If a checker is available through the host instead of a CLI, use
the host's fresh-agent mechanism and independently run the acceptance command
on the final result. Report whether an external caller enforced the gate.

Pass `--auto-skills` for auto mode and `--no-skills` for an explicit opt-out.
Standalone Supervise uses the native checker. The optional executable gate
requires Builder and Systematic installed alongside Supervise. A missing
required checker or check leaves the result unverified.
