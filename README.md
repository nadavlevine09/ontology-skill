# ontology — a Claude Code skill for ontology-grounded AI

Inspired by Palantir's Ontology and **Ontology-Augmented Generation (OAG)**: before letting an AI agent
answer questions or change data in a domain, describe that domain as typed **objects**, **links**,
**actions**, and **functions** in a single `ontology.yaml`. Then make the agent work *through* it:

- facts come from real objects it fetched, cited as `Type:id`
- relationships come from declared links, not guesses
- numbers come from declared functions, not mental math
- changes happen only through declared actions, with preconditions and human approval
- unknown terms get flagged as ontology gaps instead of improvised

Why this works, what Palantir actually does, and the research behind it:
[`skills/ontology/references/palantir-method.md`](skills/ontology/references/palantir-method.md).

## Install

As a plugin (from Claude Code):

```
/plugin marketplace add nadavlevine09/ontology-skill
/plugin install ontology@ontology-skill
```

Or copy the skill folder:

```bash
git clone https://github.com/nadavlevine09/ontology-skill
cp -r ontology-skill/skills/ontology ~/.claude/skills/
```

The helper script needs Python 3.9+ and PyYAML; with [uv](https://docs.astral.sh/uv/) it installs itself.

## Use

Ask Claude things like:

- "Build an ontology for this repo's billing domain."
- "Using the ontology, which enterprise clients have cases about to breach SLA?"
- "Escalate T-1042." → Claude proposes `escalate_ticket`, checks preconditions, shows the side effects, and waits for your yes.

The skill has four modes: **Build** (draft `ontology.yaml` from your schema, models, and docs),
**Ground** (the OAG loop for every answer or change), **Evolve** (propose edits when it hits a gap),
and **Evaluate** (an evals file of questions and expected behavior).

## Helper script

```bash
S=skills/ontology/scripts/ontology.py
uv run $S validate ontology.yaml                      # schema + cross-reference checks
uv run $S context  ontology.yaml                      # compact, prompt-ready summary
uv run $S evals    ontology.yaml ontology.evals.yaml  # evals reference real names
```

The validator catches: undeclared types in links/actions/params, missing primary keys, properties that
don't exist, bad cardinalities, glossary terms pointing at nothing, writes that delete or send things
without approval, and actions with no evals.

## Example

[`examples/support-desk/`](examples/support-desk/) — customers, tickets, agents, three actions, two
functions, a glossary, and evals.

Full projects built this way: [heat-ontology](https://github.com/nadavlevine09/heat-ontology) (New York heat-outage inspections, measured on real city data)
and [ContextKeeper](https://github.com/nadavlevine09/contextkeeper/blob/main/docs/ONTOLOGY_CASE_STUDY.md) (an AI memory tool).

## Layout

```
.claude-plugin/          plugin + marketplace manifests
skills/ontology/
  SKILL.md               the skill
  references/            Palantir method + research, file format
  templates/             starter ontology.yaml
  scripts/ontology.py    validate / context / evals
examples/support-desk/   worked example
```

## License

MIT. Independent project; not affiliated with or endorsed by Palantir Technologies.
