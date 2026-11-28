# systematic *(beta)*

A reusable agent skill and zero-dependency **Python 3.11+** runner that executes user-editable TOML/JSON checklists **one item at a time**, launching a **fresh subagent CLI** (`claude`, `codex`, `agy`, `custom`), a **shared per-task subagent** (`[[tasks]]` with `session = "shared"`), or a direct `shell` check per item and refusing to advance past unresolved runner/schema errors until each item emits a verified `done: true` completion payload. (Failed `verify_cmd` checks record `FAIL`; enable `stop_on_fail = true` and `stop_on_blocked = true` for prerequisite-dependent workflows.)

Built for **large or repeatable multi-item tasks** where you want strict item-by-item tracking, resumability, per-item logs, and deterministic exit codes — multi-page PDF proofreading, codebase/doc audits, batch migrations, or release checklists. (For small ad-hoc checks of fewer than ~8 short items, prompting an agent directly is usually faster.)

## Quick start

```bash
# 1. Check installed subagent CLIs (add --smoke for a live 1-item test)
python3 scripts/check_runner.py doctor
python3 scripts/check_runner.py doctor --smoke --runner claude

# 2. Scaffold a starter checklist (basic | audit | pdf | edit)
python3 scripts/check_runner.py init ./my-checks.toml --template basic

# 3. Preview all expanded items (items -> generators -> post_items)
python3 scripts/check_runner.py list ./my-checks.toml

# 4. Run step by step
python3 scripts/check_runner.py run ./my-checks.toml --runner claude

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

See [SKILL.md](./SKILL.md) for when to use vs. prompt directly, the full schema (`context`, `[[generators]]`, `[[post_items]]`, `verify_cmd`), runner table, and exit codes.
