---
# hyprome-dev-dots-nby5
title: 'Parallel sub-agents in one checkout: shared index swept a foreign change into a commit'
status: todo
type: bug
priority: high
created_at: 2026-10-18T10:22:54Z
updated_at: 2026-10-18T10:22:54Z
---

Goal: fix the ways parallel sub-agents in one checkout broke during the beans-run of hunt-test milestone M8 (2026-10-18), and fold the fixes into the beans-run skill (`.claude/skills/beans-run/SKILL.md`, `references/agent-brief.md`, `references/lessons.md`).

## What failed

1. **Shared git index swept a foreign change into a commit (the main failure).** Five agents worked in one checkout. The packs agent (pahunt-exp0) was turning `packs.py` into a `packs/` package and had already *staged* the deletion of `packs.py`. The sort-features agent (pahunt-6jfg) staged its own two files with `git add <paths>` and then ran a plain `git commit`, which commits the **whole index**. Commit 8030987 (`fix: sort fetched features by object id`) therefore also deleted 593 lines of `packs.py`. HEAD then had no packs module at all (the new package was still untracked), and the history credits the deletion to the wrong commit and bean.
   - Why the brief didn't prevent it: it said "`git add <specific paths>` (never `-A`)" and gave the `hash-object` / `update-index --cacheinfo` trick. Both only guard what *you* stage, not what is *already staged by others*. Nothing said to commit with a pathspec or to check the commit afterwards.
   - Caught only because the manager read `git show --stat` of the hand-back commit; the agent's report didn't mention it.
2. **Ownership lists didn't cover renames or deletions.** The brief listed files by name (`packs.py`); restructuring a module into a package is a delete plus new paths that no list anticipated, and the deletion is exactly the kind of change that lingers in the index.
3. **A spike's schema choice was reviewed only after commit.** The facts-store spike (pahunt-apbl) picked EPSG:32618 (UTM 18N) for metric geometry, poor for western PA (zone 17). The manager flagged it by message after the commit, while the same agent was already building on it. Schema-level decisions in spikes should be reviewed before follower beans start.
4. **Acceptance criteria assumed things nobody had checked.**
   - `fetch-layer --layer pgc.sgl` was given as a command, but layer keys have no source prefix, so it matched nothing.
   - The byte-identity criteria assumed raw fetches are deterministic, but the PGC server reorders features within a chunk on every request.
   - Both had to be reworded or worked around by the agents.
5. **Ownership of a file moved mid-flight.** `load_arcgis.sh` was handed from the facts agent to the new k02i agent by message. It worked, but only because the original agent had finished with that file.

## Potential fixes

- [ ] Brief template: commit with a pathspec, `git commit -m "..." -- <paths>` (commits only those paths regardless of what else is staged), then `git show --stat HEAD` and abort/fix if it holds anything outside the agent's ownership list. Never leave changes staged between tool calls: stage and commit in one step.
- [ ] Evaluate one git worktree per agent (`isolation: "worktree"` on the Agent tool, or `git worktree add` in the brief), with the manager merging or cherry-picking at review time. Trade-offs to record: shared gitignored data dirs (`data/`, env files, running services), and merge conflicts move to the manager.
- [ ] Optional guard: a pre-commit hook that rejects staged paths outside `$AGENT_OWNS` (globs set in the agent's env or a file named in the brief). Check whether agents can be given per-agent env.
- [ ] Brief template: ownership lists are globs (`pipeline/src/pahunt_pipeline/packs*`). Any rename, move or deletion of an owned file is announced in the report and committed in the same commit as its replacement.
- [ ] beans-run skill: review a spike's schema or contract (CRS, table naming, CLI shape) before dispatching beans that build on it. If the spike agent continues with follow-on beans, ask it to pause after the spike commit.
- [ ] beans-plan skill: commands and values in acceptance criteria must be run or looked up when the bean is written, and byte-identity criteria must state the determinism they assume.
- [ ] Add the incident to `references/lessons.md` under Dispatch/Review: what happened, how it was caught, and the fix that was adopted.

## Acceptance criteria

- [ ] Brief template and lessons updated with the fixes chosen above; rejected fixes listed here with the reason.
- [ ] Next multi-agent run (any repo) has no commit containing another agent's paths (check every hand-back with `git show --stat`).
