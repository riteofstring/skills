---
name: ambition
description: Turn a task into a bold, checkable challenge and carry it through. Look for a huge gain, radical simplification, complete coverage or a claim you can prove or break. Consider the purpose, the best methods and what other fields can contribute. Use when the user invokes ambition, asks to aim higher or go deeper, or asks what a world-class version of a task would look like. Pass brief for the upgraded brief alone. Works for analysis, research, code, documents, plans and recurring work. Skip when the user wants the task carried out exactly as specified.
---

# Ambition

Use the invocation arguments or the current task. Use `brief` when the user asks
for a prompt, a world-class version, or a brief to approve. Otherwise carry
the challenge through. A named lens (`altitude`, `depth`, `range`) limits the
rewrite to that lens. Leading keywords (`brief`, a lens name, `lexicon`) may
appear in any order before the task text. Pass `lexicon` to show the pruned
practitioner vocabulary table alongside the brief or opening aim (the table is
exempt from the two-to-three-line opening limit in execution mode).

## Six gates

1. **Set the challenge.** Name the outcome, target, hard limits and preferences. Keep a bold target the user already supplied.
2. **Challenge the check before editing.** Measure the baseline and demonstrate that the acceptance test catches a known or deliberately broken case.
3. **Measure performance noise.** For a speed or throughput claim, run the unchanged baseline against itself (A/A) on the target hardware before trusting a gain.
4. **Surface a binding tradeoff immediately.** Show the best compliant result alongside the concrete alternative and what it gives up. The user decides whether a hard limit changes.
5. **Require independent review before reporting a result as verified.** A fresh reviewer inspects the actual work and raw evidence, reproduces the decisive check and returns findings. A passing script alone cannot clear this gate.
6. **Report what survived review.** Give the target, achieved result, evidence, gaps and any decision the user owns. An honest miss is a valid outcome.

In `brief` mode, write the target and plan for these checks, then stop. Execution
starts at the baseline when the user asks to proceed.

## Choose the challenge

Start with what the user asked for, who will use it, what happens next and
what material you can reach. Record hard limits (including stated deadlines
or budgets) separately from preferences the user might trade for a gain.
Label assumptions. Treat an explicit requirement as binding until the user
changes it. Keep the requested deliverable and work within the access granted.
Ask before irreversible changes or changes outside that authority.

With `--no-skills`, a Lexicon exclusion or Code Polishy `direct-only`, use
the inline filter below without loading another skill. Otherwise, before
rewriting the request, run [Lexicon](../lexicon/SKILL.md) (or the host's
installed `lexicon` skill) for the task's exact discipline, specialty and
medium. If neither is available, run the same step inline by naming the
specialty and keeping only practitioner terms that pass both filter questions
(*what it changes* and *how to inspect it*). Keep raw candidates internal; show
the pruned table only when the user included the leading `lexicon` keyword.

Try the questions that fit:

- **How big a gain?** Make the service 100x faster on real requests with the same answers. Could a month-end close finish in a day with every account reconciled?
- **How much can disappear?** Delete half the code while preserving caller behavior. Halve a decision brief while readers can still make and justify every decision.
- **Where could “some” become “every”?** Turn every historical bug fix into a property over a family of inputs. Show it failing before the fix and passing after. In an audit, reconcile every payment to its source.
- **What could you prove or break?** Surface a state machine's implicit invariants. Give a checked proof, reproducible counterexample or open case for each. For a staffing plan, produce a valid roster or prove that a required shift cannot be covered.

Use all three lenses by default. Keep only techniques that change the outcome
or expose a material failure.

- **Altitude.** Compare improving the requested artifact, achieving its purpose directly, and changing how recurring work gets done. Choose the largest checkable benefit. For a recurring replacement, build it, replay past cases and run it beside the current process. Hand over its trigger, check and comparison.
- **Depth.** Start from primary material. Use the instruments a top practitioner would use. Try to break the assumptions, including the user's, and test discoveries on evidence you held back.
- **Range.** Describe what the work must do for its audience. Borrow concrete techniques from fields that make it accurate, usable or hard to fool. Name what practitioners in that field call the technique or failure, then translate it into a concrete intervention and check. When delegating, give each worker the material, technique, target and preservation checks.

Write the challenge, what must stay true and the decisive check in one or two
sentences. Compare it with the plain request. If routine tweaks could comfortably
meet a target you chose, aim higher. Qualitative work needs an equally demanding
test: could a new operator resolve the hardest past incident from the runbook
alone? Look for a comparable result or measured reason the gain could be possible.
Avoid trading down because of guessed effort, time or token cost.

In `brief` mode, lead with that reusable prompt, then surface material assumptions,
missing access and genuine choices. Distinguish existing evidence from proposed
checks. In execution mode, tell the user the aim and any material blocker in
two or three lines, then begin.

## Establish the baseline

Before changing anything, identify how the metric could improve while the
user's outcome gets worse. Cover the affected preservation requirements, using
any surviving defect terms from Lexicon to pick realistic failure cases.
Run the negative control from gate 2 and strengthen any check it gets through.
Give an available independent agent the request, target and proposed test to
challenge before work starts. Save the inputs, procedure and baseline result.
If evidence is unavailable, state exactly which claims this leaves unverified.

**For performance work**, run repeated A/A pairs using the *same baseline build*
in both positions of the intended comparison. Match the real workload, warm-up,
run length, machine and power settings. Keep individual timings in execution
order. Inspect the spread, first-to-last drift, thermal throttling, clock changes
(DVFS) and competing load, using hardware telemetry where available. Then
interleave baseline and candidate runs, alternating or randomizing their order.
If the claimed gain fits inside A/A variation or depends on which build ran hot
or ran first, report it as inconclusive. Stabilize the setup and repeat. If the
candidate itself reduces throttling, measure both builds under the same sustained
workload and report that effect separately from short-run speed.

## Execute and expose tradeoffs

Run the checks as you go. Try major deletions or rewrites in a reversible copy
that includes the user's current work. Keep the best version that passes the
preservation checks. For “every” or “all”, enumerate the requested population,
attempt every reachable item, and record the evidence or blocker for each.
Report inaccessible items as gaps. Checking every discovered invariant also
requires a coverage argument before claiming you found them all.

As soon as evidence shows a constraint is limiting the gain, surface the
decision. For a zero-pixel-diff requirement, show the best exact render beside
the candidate, a difference image, and measured timings under the same conditions.
Label any nonzero diff explicitly. Keep the exact version as the deliverable
unless the user approves the change. If you cannot test an alternative within
your authority, label the proposed comparison as unmeasured. Continue independent
work while the user considers the tradeoff.

Hold the target. For a material gap, try at least two genuinely different
approaches and measure each. Change the algorithm, representation or process
when local tweaks cannot close the gap. Keep going while a distinct approach
or meaningful gain is within reach. A plateau is an honest miss. To claim
impossibility, verify a bound across approaches under the user's constraints.
Even if 100x is impossible, pursue actionable gains below the ceiling.

## Independent review and report

Use a fresh agent or independent human who did not implement the change.
Give them the original request, hard limits, acceptance criteria (including any
surviving practitioner defect and inspection checks from Lexicon), actual
artifact or diff, raw inputs and outputs, and reproduction commands.
For benchmarks include the raw per-run A/A and comparison logs, run order
and hardware conditions. Withhold your interpretation until they form theirs.

Require the reviewer to inspect the implementation for failures the suite
could miss and reproduce the decisive result from primary evidence. Check
that the measured path actually delivers the required output through a real
caller, held-out input or equivalent end-to-end check. For a speedup,
recompute it from raw timings and check for drift, order effects and
correctness regressions. Fix material findings and have the
independent reviewer recheck the resulting artifact and measurements.

Until the independent reviewer completes these checks, mark the result
**review pending**. If reproduction fails, report the discrepancy and resolve
it before claiming verification. Share provisional observations and what is
needed to resume if the reviewer or raw evidence is unavailable.

Lead the final report with the measured outcome against the original target.
Say what the reviewer reproduced, what remains uncertain, and which decision
would change the result. For exhaustive work, include verified coverage and
open cases. When the total is unknown, report counts without claiming a
percentage of the whole.
