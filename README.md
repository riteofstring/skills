# skills

![An ivory case of blue floppy disks beside “skills” in block letters, with “by rite of string” underneath.](assets/readme-banner.png)

Skills for AI agents. Each one fixes a way agents let you down. They
work in Claude Code, Codex and any agent that reads `SKILL.md` files.

| Skill | What it does | Because agents |
| --- | --- | --- |
| [supervise](#supervise) | Keeps your current agent on the task and checks whether it stopped too soon. | give up with an obvious next step left |
| [builder](#builder) | Debates a plan, builds it, then has another agent check it. | say "done" when it is not |
| [council](#council) | Your agent works. A council of independent agents scores it and says what to fix. They repeat until it reaches your target score. | stop at "good enough" |
| [ambition](#ambition-beta) *(beta)* | Rewrites your task to aim higher before doing it: at the outcome behind it, with a professional's raw material and methods, across more fields. Then holds the work to a hard target that something else checks. | do the small task you asked for, the easy way |
| [systematic](#systematic-beta) *(beta)* | A script walks your checklist one item at a time, gives each item a fresh agent, and records every result. | can't show which items they actually did |

Builder gets work built and correct. Council takes it from correct to
excellent. Systematic handles long lists of separate items, where builder
handles one deliverable. Ambition comes before any of them: it decides what is
worth building.

Builder's heavy and fast modes and council use named reviewers. If your
agent cannot reach one of those models, the skill asks you what to use instead.

## [supervise](supervise/SKILL.md)

Use `/supervise` with whichever agent is doing the work. You can start a
task with it or invoke it midway through. The worker verifies factual claims
as it makes them and says when an assumption is still open. Before it stops,
a fresh checker looks for unfinished parts. For claims that change the answer,
it inspects the original source or reproduces the observation. If it finds a gap,
the worker gets a specific next step and checks again. The checker tries Astra Low first,
then Opus 5.5 Low, then Gemini Neon Low if a provider is unavailable.
By default the worker and checker handle the task directly. Use
`/supervise auto` to let the worker call other skills when useful.
Both forms support the same checker overrides. Their Builder aliases are
`/builder light` and `/builder light auto`.

```text
/supervise finish the import fix and check the last row
/supervise auto audit all 40 files in this folder
```

## [builder](builder/SKILL.md)

**Debates a plan, builds it, then has another agent check it.**

**The problem:** Agents say "done" when the work is not done. A test was
skipped, a piece is missing, or it is not what you asked for. You find out
later.

**What it does:**

1. **Plan.** Two other AI models debate the plan until both agree.
2. **Build.** An agent does the work.
3. **Check.** The work is tested, and another AI model checks it against
   what you asked for.

It works for code, documents, research and data. You choose the order:

- `heavy` (the default): plan, build, check. The plan is agreed before
  anything is built.
- `fast`: build first. Then the other models debate what was built, and it
  is fixed, tested and checked. Good when you want a working version early.
- `light` uses one reviewer at a time. Your agent does the work, then asks a
  fresh Astra Low agent whether there is a concrete next step it skipped.
  If Astra is unavailable, it tries Opus 5.5 and then Gemini Neon, both at low
  effort. You can choose a specific checker. It fixes confirmed problems and asks for another
  check automatically. After two follow-up rounds it reports any gaps.
  Use it in a host that can launch a second agent.

```text
/builder move the billing tables to the new schema
/builder fast prototype a drag-to-reorder sidebar
/builder light fix the CSV import dropping the last row
/builder light --no-skills audit every file in this folder
```

Heavy, fast and light auto can pick the other skills for you. It uses Ambition to frame a
stretch goal, Systematic to work through a batch, and Council when the
requested finish calls for polish or a score. Add `--no-skills` or say
“use Builder only” to skip all three for this task. You can also say “skip
Council” to exclude just that skill. Light mode still uses its Astra Low checker.

For a hard finish check, run the gate from the project directory. Give it
the original request and a test that catches the defect. It checks the
current work, sends failures back for repair and asks a fresh agent to
review the result. Require its exit code in your caller or CI job. Zero
means both checks passed. The gate prints the location of its evidence.

```sh
python3 ~/.agents/skills/builder/scripts/finish_gate.py \
  --light --verify-only \
  --artifact src/importer.py --protect tests/test_import.py \
  --task 'Fix the last-row loss in the CSV importer' -- python3 -m unittest tests.test_import
```

The current agent handles fixes. For an explicitly delegated repair loop,
replace `--verify-only` with the worker's `--runner` and `--model`.
Astra Low checks whether the worker stopped early. If Astra is unavailable, Opus 5.5 is next, then Neon. Set
`--review-model` and the matching `--review-runner` to pin a checker.
`--review-effort` sets its effort. Name the actual deliverables and acceptance files. The gate
detects changes to those tests during repairs and to those deliverables during
review. It reruns the command after the review. Use `--verify-only` to check
a version that Council already scored. If it needs a fix, get fresh scores
for the changed work. In CI, keep the gate and test inputs under CI's control.

The gate uses Python 3.11+, the sibling Systematic skill and a configured
agent CLI. Light mode uses it automatically when a meaningful executable
check is available. A skill instruction alone cannot enforce a chat host's
Done button.

## [council](council/SKILL.md)

**Your agent works. A council of independent agents scores it and says what
to fix. They repeat until it reaches your target score.**

**The problem:** Work can do what was asked and still be just okay. And an
agent that judges its own work says it is good.

**What it does:**

1. **Score.** A council of fresh AI reviewers scores the work out of 10,
   each on its own. Each one judges one thing you choose, such as design,
   wording or speed.
2. **Improve.** The main agent fixes the real problems they found.
3. **Score again.** A new council, which has not seen the old scores, scores
   the new version.
4. **Repeat** until every reviewer gives your target score (9 unless you say
   otherwise). If the feedback stops being useful first, it stops and asks
   you what to do next.

It works on an app, a page, writing, a plan or code. It does not build
something new. Builder can hand its result straight to council.

```text
/council design and UX for the settings screens, target 9
/council clarity of the pricing page copy
/builder add a credentials page, then polish design to 9 with council
```

## [ambition](ambition/SKILL.md) *(beta)*

**Rewrites your task to aim higher before doing it, then holds the work to
the higher version.**

**The problem:** Agents do the task as asked, at the size asked, by the
easiest method, and then judge their own result. You get a tidy answer to a
small question.

**What it does:**

1. **Altitude.** Aims at the outcome behind the request: the decisions a
   report feeds, or a better process than the recurring task.
2. **Depth.** Starts from raw material, uses the methods and tools a top
   professional would, and tests what you already believe.
3. **Range.** Restates the job as a verb, finds the other fields it touches,
   and applies what their people actually do. No role play.
4. **Work.** Goes straight on and does the upgraded task against a specific
   hard target that something other than the agent checks, and reports the
   real number.

```text
/ambition write the quarterly business review
/ambition depth why are customers churning
/ambition brief speed up the dashboard
```

Add `brief` to review the upgraded brief first: it shows the original beside
the upgraded version, and does no work. Based on Felix Rieseberg's
[How to be more ambitious](https://felixrieseberg.com/how-to-be-more-ambitious-a-tutorial-for-humans-with-models/).

## [systematic](systematic/SKILL.md) *(beta)*

**A script walks your checklist one item at a time, gives each item a fresh
agent, and records every result.**

**The problem:** Give an agent a long list in one conversation (40 files, 100
CSV rows, 60 links, a release checklist) and you can't prove which items it
actually did, and if it stops halfway, resuming depends on working out which
items finished.

**What it does:**

1. **List.** A zero-dependency Python script expands your checklist up front:
   explicit items, or one item per file, line, CSV/JSONL record or PDF page.
2. **Step.** By default it gives each item to a fresh agent (Claude, Codex, Antigravity
   or any CLI), or runs a shell command for checks a command can decide. It
   won't move on until the item returns a well-formed result. Commands you
   attach (`verify_cmd`) are run by the script itself, so those results are
   verified. Agent answers are checked for shape, not truth.
3. **Record.** It saves state and a report after every item, so an
   interrupted run resumes where it stopped, and the exit code says whether
   anything failed or is still pending.

Use it for roughly eight or more separate items that each need the same
treatment, or for any list where you need a resumable run and a record of every
result. For a few quick items, just ask your agent.

```text
/systematic check each row of products.csv against the live product page
/systematic draft a one-page brief for each company in leads.csv
/systematic proofread report.pdf page by page for typos and broken formatting
```

Items run one after another, so a long list takes time: `list` prints a rough
estimate before anything runs.

## Install

```bash
npx skills add riteofstring/skills
```

Or copy or symlink a skill folder into `~/.claude/skills/` (Claude Code) or
`~/.agents/skills/` (Codex and others).
