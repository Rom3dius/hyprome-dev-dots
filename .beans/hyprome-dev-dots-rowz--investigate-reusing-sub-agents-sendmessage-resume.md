---
# hyprome-dev-dots-rowz
title: Investigate reusing sub-agents (SendMessage resume, fork) to avoid cold-start context cost
status: todo
type: task
created_at: 2026-10-18T10:23:10Z
updated_at: 2026-10-18T10:23:10Z
---

Goal: find out from past Claude Code sessions whether sub-agents were reused for similar follow-on work (instead of starting a fresh agent that must onboard cold), what reuse would have saved, and whether the beans-run skill should prefer it.

## Why

The lessons say cold start is the fixed cost of every agent: CLAUDE.md, READMEs, `beans show`, and reading the code before the first edit. Reuse is possible: `SendMessage` to a finished agent resumes it from its transcript with its context intact, and the `fork` agent type inherits the manager's context. In the hunt-test M8 run (2026-10-18) neither was used for follow-on work.
- The stages agent finished pahunt-005t and pahunt-rqgl, the stage contract and fetch code.
- A fresh Opus agent then got the transform split (pahunt-tgiu) and `fetch-osm` (pahunt-c2u9), and a fresh Sonnet agent got the stable feature order fix in `fetch.py` (pahunt-6jfg). All of that was code the first agent had just read.

## Questions

- Where transcripts live and what they record per agent: `~/.claude/projects/<project>/*.jsonl` and sub-agent transcripts. Find the fields for tokens, tool calls and SendMessage resumes.
- For hunt-test runs (2026-10 onwards) and balance-rs: how many agents were resumed via SendMessage vs spawned fresh for work in the same files or module.
- Onboarding cost per fresh agent. Measure tokens and tool calls before the first Edit/Write, compared with its total.
- What a resume costs. Is the resumed transcript re-read in full, and is it prompt-cached (cache-read vs input tokens)? Does it degrade when the earlier context was large? Agents that grew past ~300k tokens were the expensive ones.
- When reuse is wrong. It's wrong when the old agent's context is mostly verification noise, when the model choice differs (e.g. Opus agent for a Sonnet-sized bean), or when the new work is in parallel with work the old agent is still doing.
- Whether `fork` from the manager is cheaper than a fresh agent for beans the manager already understands.

## Acceptance criteria

- [ ] Script (kept in scratch or `~/.claude/skills/beans-run/scripts/` if reusable) that lists agents per session with total tokens, tokens before the first edit, and whether it was resumed.
- [ ] Table for at least the hunt-test M8 run and one earlier run: agents spawned, agents resumed, onboarding tokens, and the estimated saving if same-module follow-ons had been sent to the previous agent.
- [ ] Recommendation written into `beans-run` (`SKILL.md` "Dispatch" and `references/lessons.md`). Cover when to resume an agent, when to fork, and when to start fresh, with a context-size cutoff.
