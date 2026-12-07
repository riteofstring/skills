---
name: ambition
description: Turn a task into a bold, checkable challenge and carry it through. Look for a huge gain, radical simplification, complete coverage or a claim you can prove or break. Consider the purpose, the best methods and what other fields can contribute. Use when the user invokes ambition, asks to aim higher or go deeper, or asks what a world-class version of a task would look like. Pass brief for the upgraded brief alone. Works for analysis, research, code, documents, plans and recurring work. Skip when the user wants the task carried out exactly as specified.
---

# Ambition

Agents do the task as asked, at the size asked, by the easiest method, and
then judge their own result. This skill raises the task before the work
starts, and holds the work to the raised version.

Use the invocation arguments, or the conversation's current task if there are
none. The arguments may name one lens (`altitude`, `depth` or `range`) or
`brief`.

When asked to do the task, go straight from the upgraded brief into the
work. Use `brief` mode when the user names it, asks to see the brief first,
or just asks what an ambitious prompt or world-class version would look like.

Ambition here means a better task, not a bigger one. More pages, more
features and more sections are not upgrades. Every upgrade must change the
outcome aimed at, the material used, the method, the fields brought in, or
who checks the result.

Do not weigh time, effort or token cost at any point, unless the user asks
you to. Agents are poor at estimating how long or how much work something
takes, and the guess is usually too high. Never pick a smaller aim, an
easier method or a lower target because the better one looks long or
expensive. Do not offer estimates of either. If the user gives a deadline
or a budget, treat it as a limit in step 1 and work to it.

## 1. Pin down the task

Write down, in a few lines:

- **The request**, in the user's words.
- **What happens next.** Who uses the result, and what they do with it.
- **What is reachable.** The data, files, systems and tools you can actually
  get to from here. Check instead of assuming. Note what exists but you
  cannot reach.
- **Limits.** Things that must not change, and any deadline or budget the
  user stated. Do not invent one.

Do not stop to ask. Where you cannot find something out, write your best
assumption, mark it as an assumption, and go on. Open questions go in the
report.

## 2. Run the three lenses

Use the lens the user named, or all three by default. Keep the user's
outcome in play throughout. If they already named a bold or exhaustive
target, keep it and use the lenses to improve the method and the check.
Otherwise use these questions to generate candidates as you go:

- **How big a gain?** Make it 100x faster on the workload people actually
  run, with the same answers. Could a month-end close finish in one day
  with every account still reconciled?
- **How much can disappear?** Delete half the code while preserving the
  behavior callers rely on. Or halve a decision brief while its readers can
  still make and justify every decision it supports.
- **Where could “some” become “every”?** Turn every bug fix in the project's
  history into a property test. For each fix, find a rule that covers a
  family of inputs and check that it fails before the fix and passes after.
  In an audit, reconcile every payment to its source record.
- **What could you prove or break?** Surface the implicit invariants in a
  state machine. For each candidate, give a checked proof under stated
  assumptions or a reproducible counterexample. For a staffing plan, can
  you cover every required shift or exhibit a shift that cannot be filled?
  Record open cases.

### Altitude: aim at the outcome, not the task

A request is the user's best guess at how to get an outcome. Ask what they
want to happen after this task is done, and what goal sits behind the stated
goal. Then write the task at three levels:

1. **The task, fully fed.** The same deliverable, but built from everything
   relevant you can reach, not only the inputs named. It answers the
   questions the user's next step depends on, not only the one they asked.
2. **What it is for.** Skip past the deliverable to the thing it exists to
   cause: a decision made, an action taken, a problem gone, an experience
   had. Do the work that gets that directly. If it feeds decisions, name
   them and prepare each with options and the case for and against.
3. **A better way.** If the deliverable's form limits the result, look for
   a better way to serve its purpose. Build and test what you can.
   For recurring work, consider a standing replacement. Repeated crash
   fixes might become a check that catches the next crash before release.
   Replay past cases and run the replacement beside the current process.
   Hand over what runs, what triggers it, what checks it and how the two
   compare. If the comparison is still running, name what will decide it.

Altitude fits work with an end result someone needs. A good sign is that
people will hold meetings about the result. It fits poorly when the thing
itself is the point, such as a piece of creative work. Do not climb past
what can be acted on: "make the business succeed" is too high to work from.
The ceiling is the highest level where you can still name the material, the
method and the check.

Level 3 often needs the surroundings changed first so an agent can run it
end to end: records that must become fetchable, a way to tie a result back
to its cause, a place to reproduce and verify. Make those changes within
the limits in step 1, and name the rest.

### Depth: work the way the best in the field work

Answer four questions about the task:

1. What would a top professional in this field do here that the request does
   not ask for?
2. What is the rawest material they would start from, in place of summaries
   someone already digested?
3. Which specific methods, instruments and tools would they use? Name them.
4. What, other than you or the user, could show the result is right?

Consider each of the following for the brief:

- **The real instruments.** Adopting a profession's vocabulary is not
  adopting its method. If the field uses a database, a statistical model, a
  profiler, a simulation, a proof checker or a primary-source search, plan
  to use that, not a table of guesses.
- **Tests of what is believed.** List the assumptions the task rests on,
  including the user's. For each, write how you will try to reproduce it
  from the raw material, and how you will try to break it.
- **A search for something new.** Plan to look, once you are in the raw
  material, for what nobody has asked about, and to check any finding on
  material you did not use to find it. Aim for a result the field's own
  experts could learn from.

### Range: bring in the other fields

1. **Say the job as a verb.** Replace the noun for the deliverable with what
   it has to do, and to whom. "A status report" becomes "get people who were
   not there to believe a story about cause and effect, and to decide while
   still unsure".
2. **List the fields that verb touches.** Ask who you would bring together
   if everything depended on this result. Consider who can make the content
   right, who understands its audience, who could expose a failure, and
   who outside the obvious fields has solved a similar problem.
3. **For each field, name the concrete thing its people do**, the tool or
   medium they do it in, and what that adds here. A field's own tool may fit
   better than the obvious one, for example a rendered 3D model in place of
   a written description of a space. Keep a field only if its technique
   changes the result.

Do not role play. A role is a way to find a field and its technique. Asking
an agent to write like a journalist changes the tone. Doing what a
journalist does, which is finding the single claim the evidence supports and
cutting the rest, changes the work.

If the host can run separate agents, give each kept field to one, with the
technique to apply and the material to apply it to, never a persona, and
combine the results yourself. Otherwise apply the techniques one after another.

## 3. Write the upgraded brief

After considering the selected lenses, choose the challenge with the
largest checkable benefit for the user. When a change to the requested
artifact delivers that gain, keep its form and push the target. Keep only
methods and fields that help achieve it or detect a miss.

- **The outcome.** State the chosen challenge in one sentence. Honor each
  deliverable the user asked for. If the upgraded work already supplies it,
  point to where the user gets it. When altitude is not in use, keep the
  original outcome.
- **The material** it starts from.
- **The methods, tools and fields** it uses.
- **The hard target.** Keep an already ambitious target, including one at
  a natural limit. Otherwise aim unreasonably far past the request. If they
  asked for twice as fast, aim for fifty times. Where a number would be
  artificial, demand an equally bold, observable pass/fail result. Could a
  new operator resolve the hardest past incident using the runbook alone?
  Name the baseline, what must stay true and how the judge will check both.
  For “every” or “all”, take the population from the user's request. State
  how you will enumerate it or justify the model boundary. Inaccessible
  items count as gaps. If the total is unknown, report what you covered
  and what is missing without claiming a percentage for the whole.
  A proof for every candidate you found establishes completeness only if
  you also show why the search covers the stated class.
- **Why it can be done.** Treat the target as solvable. Look for a case
  where someone already reached something comparable, and name it: a target
  someone has hit is easier to hit again. Name only a case you can point
  to. If you find none, say so.
- **The outside judge.** Do not grade your own work. Best is a tool you can
  run that answers at once, such as a test, a benchmark, held-out data or a
  calculation done a second way. Next best is a separate agent or a named
  human. Give that judge the test, the result, the source material and the
  means to redo the check. Withhold your reasoning and your own view of the
  result. An agent judge must redo the check from the source material
  itself, by recomputing, re-querying or rerunning. Its opinion alone is
  not a pass.
  When a human judgment is needed, proceed with the available checks
  and mark that judgment pending until received.
- **What is out of reach.** The access, data, tools or machine it needs and
  does not have.
- **What it will not do.**

Write the target and the test before any work starts. You may raise the
target later if the material shows more is possible. Never lower it to fit
the result.

Compare the plain version and the upgraded brief. What does each start
from, what does it do, and what would the user get? Point to the gain
or the evidence the upgrade adds. If the only difference is more output,
or if routine tweaks would comfortably meet the target you chose, return
to step 2. Cite existing measurements and label predictions as estimates.

**Default: go straight on.** Tell the user in two or three plain lines
what you are now aiming at, the target, and anything out of reach that is
holding the aim back. If you had to assume what the work is for, say what
you assumed. Say all this at the start, not only in the report. Then
start step 4 in the same turn. Do not wait for a reply.

Whenever you write to the user, describe the aim in plain words. Never
refer to a level by number or to a lens by name: they have not seen them.

The outcome you aim at may rise as far as the ceiling. What you are allowed
to touch does not rise with it. Aiming higher is not going outside the
request. Stop and ask first only before a change that is hard to undo, or
before changing systems, data or anything belonging to other people that
the request gave you no leave to change.

**In `brief` mode**, lead with a prompt the user can hand straight to
another agent. Put the challenge, what must stay true and the decisive
check into one or two sentences. Show what changed from the original
request. Recommend the boldest checkable aim that serves the user's goal.
Offer alternatives only when they lead to genuinely different outcomes
or involve a tradeoff the user owns. Distinguish existing evidence from
checks that will first run after approval.
Then stop. When the user asks to proceed, apply their choices and
carry on from step 4. Keep the target unless they change it.

## 4. Do the work

Before changing the work, including when resuming from a brief, ask how
the metric could improve while the result gets worse. Check existing and
new tests against what must stay true. Cover each reachable preservation
requirement the proposed change could affect. If one cannot be checked,
identify the gap and limit the claim to the behavior actually verified.
Run a known failure or a deliberately broken example through the judge.
Strengthen the check until it catches the failure. Give an available
independent agent the request, outcome and test to challenge without
seeing your plan.
Have the judge measure the baseline with those checks. Record any missing
baseline and how it limits the comparison.
If the user's target already holds under independent verification, report
that finding. If a target you chose leaves a meaningful gain on the table,
raise it before proceeding.

- Start from the raw material, with the named instruments. If one is
  missing, install it. If you cannot, ask for it and carry on with
  everything that does not need it. Do not swap in an easier method without
  saying so.
- Carry out every upgrade the brief names, and only those. Where the brief
  has them: run each test of what is believed, apply each kept field's
  technique, do the search for something new, and run the attacking field
  against the near-final result and fix what it finds. A field or test that
  is named in the brief and never run is a failure of the brief.
- Never invent the material. If the data cannot be reached, say what is
  missing and what could be done without it.
- For exhaustive work, keep going through the requested population while
  reachable items are untried. Batch them when the same check applies.
  For each item, record the result and evidence, the attempt that left it
  unresolved, or the access needed to attempt it.
- Run the outside judge early and again after each change. Before claiming
  success, check how a passing result could still miss the user's goal.
  Check the benchmark, test or model against independent evidence from
  the finished work, whoever built it. Replay a held-out workload, exercise
  actual callers, or check the model's assumptions and transitions against
  the implementation.
  Give an available independent reviewer the materials to repeat this check.
- Try major deletions and rewrites in a reversible copy or checkpoint that
  includes the user's current work. On a miss, deliver the best measured
  version that passes the preservation checks. If none improves on the
  baseline, keep the baseline.
- Hold the target. Measure what accounts for the gap. If removing the
  biggest cost in the current approach still falls short, change the
  algorithm, representation or process. To rule out the target, verify
  a bound that holds across approaches under the user's constraints.
  Use a checked proof, a measured unavoidable floor, or an independent
  derivation from the source evidence. A bound rules out gains beyond it.
  If 100x is impossible and the ceiling is 40x, keep pursuing gains below
  40x while a material improvement remains actionable. Report the original
  target, bound, best verified result and binding constraint.
- For a remaining material gap, tackle the blocker in at
  least two really different ways and have the judge score each. Two is the
  least, not the goal: go on while the judge's score is still moving, failed
  points are still being cleared, or a really different approach is
  untried. If the blocker is missing access or
  a missing judge, report it at once with what would unblock it, and finish
  everything else.
- Failure is allowed. A hard target missed, with honest numbers, beats an
  easy one met.
- Give a worker agent the target, limits, preservation checks and any
  comparable case. Ask it to treat the target as solvable, hold it even
  when the method looks demanding, and report an honest miss.
- Act on what you find. If the work shows a better method, a stronger test
  or a higher target for the same outcome, within the same limits, change
  the brief, note the change and run the judge again. Only a new outcome,
  or something that needs leave you do not have, goes in the report as a
  proposal.

## 5. Report

**How to word it.** Write for a busy reader who will act after one read. Use
short, simple sentences and plain words. Lead with the outcome. Then list
each decision the user must make: the options, and for each one what it
means for them, for and against, with your recommendation. Leave out process
detail unless they ask. Give each part its own short heading so the reader
can scan it, for example **Outcome**, **Decisions**, **Details**. When a
picture explains it faster, such as the target against the result or a
before-and-after, show one: use the host app's way to show a chart or image
if it has one, and otherwise a small table or a plain-text bar chart. Use
the same plain language in `brief` mode and keep its prompt-first format.

Under **Outcome**, say what the user asked for, what you raised it to,
what you actually delivered, the target, and what the judge measured. For
an exhaustive claim, give verified coverage, the total in scope and open
cases. Say when the total itself is unknown. Say
which parts the judge verified and which are your own judgment. If no
judge has checked the result yet, say "not yet judged" and do not present
it as verified. Under **Decisions**, include the next step up in ambition
as an option.
Under **Details**, keep only what changes what the user does next: what was
found that nobody asked for, beliefs that broke, assumptions you made in
step 1 that they should confirm, and what was not done or not checked and
what blocked it.
