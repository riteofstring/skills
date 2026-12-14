---
name: lexicon
description: Build the working vocabulary an experienced practitioner uses to make, critique and verify work in a specific field, then filter it down to the terms that actually change the task, prompt or review. Use when the user invokes lexicon, wants domain-specific terminology to sharpen a prompt, plan or critique, or when another skill (such as ambition) needs practitioner distinctions before framing or reviewing work in any field.
---

# Lexicon

Use the invocation arguments or the current task. Use this skill standalone to
surface a field's working vocabulary and sharpen a prompt or brief, or as a
pre-step inside another skill (such as `ambition`) or mid-task.

The goal is not to sound expert. Professional vocabulary gives an agent more
concrete dimensions along which to build, critique and verify the work — turning
vague wishes ("make it smoother", "make it cleaner") into specific levers and
checkable failure modes.

## 1. Lock onto the exact specialty

Identify the discipline, sub-specialty and medium before listing a single word.
Different specialties in the same field use different working terms: *3D
gameplay character animation*, *UI motion design* and *2D cel animation* do not
share the same levers or defects.

Infer the specialty from the supplied material and context first. If it is
still ambiguous, state a reasonable assumption and — in standalone mode — ask
only when the choice would materially change the vocabulary.

If the task crosses fields, name the primary craft and up to two adjacent
specialties whose vocabulary exposes real levers or failure modes.

## 2. Gather candidate terms

Build a private candidate list across four buckets:

- **Parts and levers.** The components and variables practitioners distinguish
  and adjust.
- **Methods and representations.** The techniques, tools, views and instruments
  they work in.
- **Qualities and tradeoffs.** The properties they pursue and what they balance
  against them.
- **Defects and checks.** What a demanding senior reviewer flags when rejecting
  weak work, and the concrete checks that reveal those failures.

Ground candidates in the supplied material and established practice. Where a
term is uncertain or consequential, verify it against primary sources; if you
cannot verify it, mark it `(unverified)` in the `Term` cell or drop it. Never
invent terms, standards or numerical thresholds.

Do not aim for a fixed word count. Keep as many terms as genuinely earn a job
for the scope of the request.

## 3. Give every term a job

Pass each candidate through a two-question filter (*what it changes* and *how
to inspect it*) to build the pruned table:

| Term | What it changes | How to inspect it |
| --- | --- | --- |
| *e.g. Foot sliding* | Contact constraints on planted feet | Frame-step contact frames against the ground |
| *e.g. Cross-grain construction* | Fastening detail for seasonal wood movement | Check slot clearance against expected expansion |
| *e.g. Uncapped indemnity* | Risk allocation and liability cap in a contract | Check for an explicit cap, carve-outs and survival limit |

- **With a task or prompt:** keep only terms that sharpen the target, method,
  preservation constraints or review rubric. For a purely mechanical edit where
  no domain term changes a decision or check, return an empty table rather than
  inventing filler jargon.
- **With a field only (no specific task):** filter against the typical work of
  the specialty and return a fuller table grouped by the four buckets.
- **Drop decorative jargon.** If removing a term changes no decision and no
  check, cut it.
- **Do not confuse vocabulary with prescription.** Knowing a technique exists
  (such as *smears* or *squash-and-stretch*) does not mean this task should use
  it. Only include techniques warranted by the request and constraints.

## 4. Deliver or hand off

Keep the raw candidate list internal unless the user explicitly asks for the
wider list. Use exact terms where they add precision, and translate unfamiliar
terms into plain language when the audience is outside the field. Preserve any
`(unverified)` mark in the table and downstream use, or drop the term if that
qualification cannot be retained.

- **Standalone.** Present the identified specialty and the pruned table
  (`Term`, `What it changes`, `How to inspect it`). When a task, prompt or brief
  is supplied, standalone `/lexicon` defaults to returning the pruned table and
  a sharpened prompt or brief, then stopping — even for bare imperatives —
  unless the user explicitly asks to execute it or invoked `lexicon` inside an
  active task. When executing, apply the surviving terms and verify the result
  against the `How to inspect it` column.
- **Called by another skill or by an agent mid-task.** Keep the pruned table
  internal unless the user asked to see it (for example, via a `lexicon` flag).
  Do not pause to ask about specialty ambiguity; state the assumed specialty
  and pass any material ambiguity back to the caller. Return:
  - the identified specialty and any stated assumption or ambiguity;
  - the pruned table (possibly empty), with any `(unverified)` marks intact.

  Callers typically use the surviving terms to sharpen their brief or target
  (preserving length limits), choose preservation checks and negative controls
  (from defect terms), and inform independent review rubrics (from inspection
  terms).
