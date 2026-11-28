# systematic *(beta)*

An agent skill whose Python runner, not the agent, walks a checklist one item
at a time. By default every item gets its own fresh subagent (`claude`, `codex`, `agy` or
any CLI via `custom`) or a deterministic `shell` command, and must return a
schema-checked result before the next item starts. Nothing is skipped or
merged, interrupted runs resume, and `report.md` plus the exit code give exact
counts.

Use it for any list of separate items that need the same treatment: auditing
files or docs, checking CSV/JSONL records, link checks, batch edits and
migrations, proofreading pages, release checklists, research questions. For
small ad-hoc checks (fewer than ~8 short items), prompting an agent directly is
usually faster, unless you need a resumable run or an audit record. For one deliverable that needs a plan and review, use
[builder](../builder/SKILL.md).

Results are checked for shape, not truth. Only `verify_cmd` and `shell` items
are verified by the runner itself; see [SKILL.md](./SKILL.md) for the full
guarantees.

Live-tested with Claude Code 2.1.331, Codex CLI 0.171.0 and Antigravity CLI
1.5.14 (`doctor --smoke`). Re-run `doctor --smoke --runner <cli>` after
upgrading a CLI.

## Quick start

```bash
# 1. Check installed subagent CLIs (add --smoke for a live 1-item test)
python3 scripts/check_runner.py doctor
python3 scripts/check_runner.py doctor --smoke --runner claude

# 2. Scaffold a starter checklist (basic | audit | records | edit | pdf) for your agent's CLI
python3 scripts/check_runner.py init ./my-checks.toml --template records --runner codex

# 3. Preview all expanded items, with a rough time estimate
python3 scripts/check_runner.py list ./my-checks.toml

# 4. Run step by step (uses the runner in the checklist; --runner overrides it)
python3 scripts/check_runner.py run ./my-checks.toml

# 5. Resume an interrupted run
python3 scripts/check_runner.py run ./my-checks.toml --resume ./.systematic-runs/<run-id>
```

## Install as an agent skill

```bash
npx skills add riteofstring/skills
```

Or symlink `systematic/` into `~/.agents/skills/systematic` and `~/.claude/skills/systematic`.

## Tests

```bash
python3 scripts/test_check_runner.py -v
```

See [SKILL.md](./SKILL.md) for when to use it, the full checklist format
(`context`, `[[tasks]]`, generators, `[[post_items]]`, `verify_cmd`), the runner
table and exit codes.
