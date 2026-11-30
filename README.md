# skills

![An ivory case of blue floppy disks beside “skills” in block letters, with “by rite of string” underneath.](assets/readme-banner.png)

Skills for AI agents. Each one fixes a way agents let you down. They
work in Claude Code, Codex and any agent that reads `SKILL.md` files.

| Skill | What it does | Because agents |
| --- | --- | --- |
| [builder](#builder) | Debates a plan, builds it, then has another agent check it. | say "done" when it is not |
| [council](#council) | Your agent works. A council of independent agents scores it and says what to fix. They repeat until it reaches your target score. | stop at "good enough" |
| [ambition](#ambition-new-untested) *(new, untested)* | Rewrites your task to aim higher before doing it: at the outcome behind it, with a professional's raw material and methods, across more fields. Then holds the work to a hard target that something else checks. | do the small task you asked for, the easy way |
| [systematic](#systematic-beta) *(beta)* | A script walks your checklist one item at a time, gives each item a fresh agent, and records every result. | can't show which items they actually did |

Builder gets work built and correct. Council takes it from correct to
excellent. Systematic handles long lists of separate items, where builder
handles one deliverable. Ambition comes before any of them: it decides what is
worth building.

Both builder and council check the work with Claude and GPT models. If your
agent cannot reach one of those models, the skill asks you what to use instead.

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

```text
/builder move the billing tables to the new schema
/builder fast prototype a drag-to-reorder sidebar
```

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

## [ambition](ambition/SKILL.md) *(new, untested)*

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
