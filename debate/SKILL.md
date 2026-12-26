---
name: debate
description: Run a multi-model discussion to test whether an idea, plan, tradeoff or claim holds up, and surface genuine consensus and disagreement. Starts with blind independent takes, then runs anonymized cross-examination so agents challenge each other without anchoring or artificial pro/con roleplay. Use when the user invokes debate or wants multiple agents to think through a question, decision or value judgment rather than build or iterate on work. Pass blind for one-shot independent takes with no cross-talk.
---

# Debate

For Code Polishy `direct-only`, use the verified entrypoint. Instruct each
participant to stay on its assignment and skip skill selection or re-entry.

Use the invocation arguments, or the conversation's current question, proposal
or decision if there are none. You do not build, edit files, score work out of
10, or iterate on an artifact. Your job is to surface where strong independent
models agree, where they genuinely split, and why.

Establish four things from the request and context, asking only if the core
question itself is unclear:

- **Question:** what the seats are weighing (whether something is worth doing,
  a design or product tradeoff, a plan, a claim, or competing options).
- **Mode:** `collaborative` (default) runs a blind opening round followed by
  anonymized cross-examination. `blind` (also `independent` or `one-shot`) runs
  Round 1 only with no cross-talk.
- **Lenses (optional):** by default every seat evaluates the same question as a
  generalist from its own judgment. If the user names perspectives (for
  example, product, engineering, user), assign them explicitly.
- **Materials:** the relevant files, links, constraints, or a short neutral
  summary of the current thread so every seat starts from the same facts.

**Frame the question neutrally.** Strip out your own leanings and avoid leading
phrasing ("why is X better?"). If the user has a hypothesis or preference,
state it as a hypothesis to test, not a conclusion to defend.

**Honest positions, not forced sides.** Unless the user explicitly asks for
assigned pro/con or devil's-advocate roles, every seat argues its genuine view
from the evidence. Real consensus is a valid outcome; real disagreement should
be sharpened rather than smoothed over into polite compromise.

## 1. Seats

By default, convene three seats — one from each model family below — so
disagreements reflect different priors rather than three copies of the same
bias:

- Gemini Neon (latest)
- Claude Fable (latest)
- GPT Astra (latest)

Resolve each to the latest available version of that model family in the
runtime. Use default reasoning settings unless the user specifies otherwise.

Honor user overrides of models, perspectives, round limits and seat counts. If
there would be more than six seats, confirm with the user first.

Before Round 1, discover which models and runners are available. A runner is a
way to launch a separate agent, such as a subagent tool, CLI or API. If a
requested model, setting or suitable runner is unavailable, report all missing
capabilities together and ask before Round 1; never substitute silently.

Assign each seat a stable anonymous label (`Seat A`, `Seat B`, `Seat C`, ...)
for cross-examination so seats judge arguments rather than model brands. Keep
the mapping from label to model in your private notes and reveal it only in the
final report.

## 2. Keep seats fresh and read-only

Every seat in every round runs as a **fresh agent** with no inherited
conversation context — never a fork or clone of your session. Run all seats in
a round in parallel when supported, and wait for every seat before synthesizing
or launching the next round.

Include these constraints in every brief:

> Read-only discussion: do not edit files, create commits, start servers, or
> delegate to other agents. Inspect supplied files or primary sources if needed
> to check facts, and leave the workspace unchanged. Do not contact other seats.

If a seat fails, returns an unusable response, or leaks prohibited context
(such as another seat's Round 1 answer during Round 1), confirm the original
run has ended, fix the input if needed, and launch a fresh replacement. Report
persistent failures rather than silently dropping a seat.

If you save raw briefs and responses to disk, use a temporary working directory
such as `/tmp/debate/<slug>/` and pass each seat only the inputs meant for its
round.

## 3. Round 1 — Blind opening

No seat sees another seat's output or your personal opinion in Round 1. Give
every seat the same neutral brief containing:

- The question and what decision it informs.
- The relevant context, constraints, and file paths or materials.
- The seat's lens, if the user asked for distinct perspectives.
- The read-only constraints from section 2.
- The Round 1 response structure (under 500 words):
  1. **Stance:** a clear one-sentence position (for example: worth doing,
     skip, conditional on X, or pick option B).
  2. **Strongest case:** the 2–4 facts, tradeoffs or mechanisms that most drive
     your stance. Cite specific files, numbers or constraints where relevant.
  3. **Biggest risk or flaw:** the strongest reason your own stance could be
     wrong, or the main downside of the preferred path.
  4. **What would change your mind:** the concrete evidence, constraint or
     counter-argument that would flip your position.

**When to stop after Round 1:**

- In `blind` mode, always stop after Round 1 and go straight to section 5.
- In `collaborative` mode, if every seat already agrees on both the bottom-line
  stance and the core reasoning with no meaningful tension left to test, stop
  early and note that Round 2 was skipped due to clear Round 1 consensus.

## 4. Round 2 (and optional Round 3) — Cross-examination

In `collaborative` mode, when seats disagree, hold different conditions, or
rely on competing assumptions, run Round 2.

Give each seat a fresh prompt containing:

- The original neutral brief and materials.
- Its own Round 1 response (labeled as its own).
- The other seats' Round 1 responses, anonymized (`Seat A`, `Seat B`, `Seat C`)
  with no model names and no coordinator commentary.
- The read-only constraints from section 2.
- The Round 2 instructions (under 400 words):
  1. **Updated stance:** `UNCHANGED`, `MODIFIED`, or `CHANGED`, followed by
     your current one-sentence position.
  2. **What holds up:** where another seat made a point you agree with or
     missed in Round 1 (cite the seat label).
  3. **Where you still push back:** the exact claim, assumption or value
     judgment you reject, and why. Do not concede just to be polite or reach
     agreement.
  4. **What would settle the split:** the single test, fact or user preference
     that separates your view from the opposing seat(s).

**Round 3 (optional, hard cap at 3 rounds):** Stop after Round 2 by default.
Run one final Round 3 *only* if Round 2 surfaced a decisive new fact, flaw or
counter-argument that other seats have not had a chance to answer. Give each
seat the anonymized Round 2 deltas and ask only for a final stance (`UNCHANGED`,
`MODIFIED`, or `CHANGED`) and the sharpest remaining reason (under 250 words).
Never run past Round 3 unless the user explicitly asks for another round.

## 5. Final report

**How to word it.** Write for a busy reader who will act after one read. Use
short, simple sentences and plain words. Lead with the outcome. Do not flatten
genuine disagreements into "it depends" or bury the verdict under seat-by-seat
transcripts. Give each part its own short heading so the reader can scan it.

Include:

- **Outcome:** one short paragraph stating whether the panel reached consensus,
  conditional consensus, or a genuine split — followed by a compact table:

  | Seat | Model | Round 1 | Final | Shifted? |
  | --- | --- | --- | --- | --- |
  | Seat A | ... | ... | ... | No / Modified / Yes |

  *(In `blind` mode or Round-1 consensus, omit the `Final` and `Shifted?`
  columns.)*

- **Where they agree:** the conclusions and risks that held up across seats.
- **Where they disagree:** the exact fault lines — who holds which side and
  the specific assumption, tradeoff or evidence driving the split.
- **What shifted** *(collaborative mode only)*: any argument that genuinely
  moved a seat, or "No seat changed its core stance."
- **What would settle it:** the concrete decision, test, or missing fact left
  for the user, plus options with brief pros/cons if there is a choice to make.
  If you add your own recommendation, label it clearly as the coordinator's
  take.
- **Details:** mode, rounds run, models/runners used, any failed or replaced
  seats, and where raw transcripts are saved (if written to disk).
