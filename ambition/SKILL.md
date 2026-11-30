---
name: ambition
description: Raise the ambition of a task before doing it. Rewrites the request three ways (altitude aims at the outcome behind the request, depth uses the raw material, methods and tools a top professional would, range brings in the other fields the job touches), then goes straight on to do the upgraded work against a specific hard target that something other than the agent checks. Use when the user invokes ambition, asks to be more ambitious, to aim higher, to go deeper, or asks what a world-class version of a task would look like. Pass brief to get only the upgraded brief for review, with no work done. Works for analysis, research, code, documents, plans and recurring work. Not for tasks where the user wants exactly what they asked for and no more.
---

# Ambition

Agents do the task as asked, at the size asked, by the easiest method, and
then judge their own result. This skill raises the task before the work
starts, and holds the work to the raised version.

Use the invocation arguments, or the conversation's current task if there are
none. The arguments may name one lens (`altitude`, `depth` or `range`) or
`brief`.

By default, go straight from the upgraded brief into the work without
waiting for approval. With `brief`, or when the user asks to see the brief
first, show the brief and stop.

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

Use all three unless the user named one. If they named one, use only that
one and leave the rest of the task as asked.

Run altitude first and choose the outcome. Then run depth and range on that
outcome, not on the original request: a higher aim needs different experts,
material and fields. Run them on the original deliverable too only where it
is still being delivered. Drop a lens only after trying
it, and say in one line what you tried and why it gave nothing.

This step is thinking, not doing. Each lens produces upgrades to write into
the brief. They are carried out in step 4.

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
3. **A better way.** Question the form of the deliverable itself. Find a
   better way to get its purpose than this kind of deliverable, and where
   the work comes round again, make it stand so the task need not be asked
   again. "Fix this crash" becomes "keep the app free of crashes". Build it,
   show on past cases that it would have done better than the current way,
   and run it beside the current way. A design or a proposal alone does not
   count when you could have built and tested it. Where you cannot, deliver
   every part that can run now and name the exact thing in the way. Hand it
   over with four facts: what runs, what sets it off, what checks it, and
   how it compares with the old way. If the side-by-side run is still going
   when you finish, say what will decide it and who or what will check.

Altitude fits work with an end result someone needs. A good sign is that
people will hold meetings about the result. It fits poorly when the thing
itself is the point, such as a piece of creative work. Do not climb past
what can be acted on: "make the business succeed" is too high to work from.
The ceiling is the highest level where you can still name the material, the
method and the check.

Level 3 often needs the surroundings changed first so an agent can run it
end to end: records that must become fetchable, a way to tie a result back
to its cause, a place to reproduce and verify. Make those changes within
the limits in step 3, and name the rest.

### Depth: work the way the best in the field work

Answer four questions about the task:

1. What would a top professional in this field do here that the request does
   not ask for?
2. What is the rawest material they would start from, in place of summaries
   someone already digested?
3. Which specific methods, instruments and tools would they use? Name them.
4. What, other than you or the user, could show the result is right?

Then write these into the brief:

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
   if everything depended on this result. Cover three groups: the fields
   that make the content right, the fields that make it land with the people
   it is for, and at least one whose job is to attack it, such as an
   auditor, a security tester or an opposing lawyer. Also try at least two
   fields from outside the obvious set, ones nobody would normally consult
   for a task like this. The surprising field is where the largest gains
   tend to be.
3. **For each field, name the concrete thing its people do**, the tool or
   medium they do it in, and what that adds here. A field's own tool may fit
   better than the obvious one, for example a rendered 3D model in place of
   a written description of a space. Keep a field only if its technique
   changes the result. That goes for the unlikely fields too: if none earns
   its place, say in one line which you tried and why they fell away.

Do not role play. A role is a way to find a field and its technique. Asking
an agent to write like a journalist changes the tone. Doing what a
journalist does, which is finding the single claim the evidence supports and
cutting the rest, changes the work.

If the host can run separate agents, give each kept field to one, with the
technique to apply and the material to apply it to, never a persona, and
combine the results yourself. Otherwise apply the techniques one after another.

## 3. Write the upgraded brief

Merge the upgrades into one brief. Every run needs all of the parts below,
including a run with a single lens.

- **The outcome.** When altitude is in use, take the highest level under the
  ceiling that the task fits. If you take a lower one, name what is in the
  way and what would remove it. When altitude is not in use, the outcome is
  the request as asked. Either way, still deliver what the user first asked
  for. Add work from the levels in between only where it serves the outcome.
- **The material** it starts from.
- **The methods, tools and fields** it uses.
- **The hard target.** A number or a pass/fail test, set unreasonably far
  past what the user asked for, not just past a first attempt. If they
  asked for twice as fast, aim for fifty times. If it feels comfortable, it
  is too low. For work with no natural number, write the
  test a hard critic in the field would apply, as pass/fail points someone
  else can observe and can fail. The target belongs to the outcome you
  chose, not to the original deliverable.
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
  not a pass. The judge must be able to fail the work. When the judge is an
  agent or a person, have it harden the test before work starts, from the
  request and the outcome alone, without seeing your plan. It should send
  back a test that is too soft.
- **What is out of reach.** The access, data, tools or machine it needs and
  does not have.
- **What it will not do.**

Write the target and the test before any work starts. You may raise the
target later if the material shows more is possible. Never lower it to fit
the result.

Then prove the brief is a real upgrade, with evidence and not your own
impression:

1. Write the plain version in three lines: what it starts from, the method,
   and what comes out.
2. List the actions in the upgraded brief that the plain version lacks:
   material opened, instruments run, fields applied, checks made. If the
   list is empty, or holds only more sections or more words, go back to
   step 2.
3. Check the target against the plain version. Where something already
   exists to measure, such as the current state or a quick first attempt,
   have the judge measure it. Where nothing can be measured yet, which is
   always so in `brief` mode, say for each pass/fail point why the plain
   version would fail it, and label that as your own estimate, not judged.
4. If the plain version passes, the target is not asking for the upgrade.
   Raise it. Or, if the target is already hard and the upgrade fixes a
   weakness the test does not catch, such as an untested belief or a
   result nobody has checked, add a test for that weakness.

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

**`brief` mode, or when the user asked to see the brief first:** show the
original request beside the upgraded brief. Offer the real choices: how far
to raise the aim, the target, and any field you were unsure about. For each
option, say in plain words what the user would get, the case for and
against, and which you recommend. Say that nothing has been tested yet.
Then stop and do no work. When the user replies, apply their choices and
carry on from step 4. Keep the target unless they change it.

## 4. Do the work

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
- Run the outside judge early and again after each change, not once at the
  end.
- Hold the target. Do not lower it quietly. When it looks out of reach, find
  the one thing blocking it and work on that.
- Keep going. Do not report a miss until you have gone at the blocker in at
  least two really different ways and had the judge score each. Two is the
  least, not the goal: go on while the judge's score is still moving, failed
  points are still being cleared, or a really different approach is
  untried. If the blocker is missing access or
  a missing judge, report it at once with what would unblock it, and finish
  everything else.
- Failure is allowed. A hard target missed, with honest numbers, beats an
  easy one met.
- When you brief another agent, give it the target, tell it the target is
  solvable, name the comparable case, and tell it an honest miss is
  acceptable.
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
if it has one, and otherwise a small table or a plain-text bar chart. This
applies to the final report and to the brief shown in `brief` mode. The
short opening note in default mode stays two or three lines.

Under **Outcome**, say what the user asked for, what you raised it to,
what you actually delivered, the target, and what the judge measured. Say
which parts the judge verified and which are your own judgment. If no
judge has checked the result yet, say "not yet judged" and do not present
it as verified. Under **Decisions**, include the next step up in ambition
as an option.
Under **Details**, keep only what changes what the user does next: what was
found that nobody asked for, beliefs that broke, assumptions you made in
step 1 that they should confirm, and what was not done or not checked and
what blocked it.
