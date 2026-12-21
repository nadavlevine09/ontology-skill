---
name: ontology
description: Ground AI work in a typed domain ontology (objects, links, actions, functions), modeled on Palantir's Ontology and Ontology-Augmented Generation (OAG). Use when the user asks to "build an ontology", "model this domain", "ground the agent", or when answering questions or making changes in a domain that has an ontology.yaml. Also use when an agent keeps inventing fields, mixing up entity names, doing math in its head, or writing to data it should not touch.
---

# Ontology: ground the model in a typed picture of the domain

Palantir's core idea: don't point an LLM at raw tables and documents. First describe the business as
**objects** (nouns), **links** (relationships), **actions** (allowed verbs, with rules), and **functions**
(deterministic logic). Then make the model work *through* that layer: it looks up real objects, follows
real links, calls real functions for numbers, and can only change things through declared actions that a
human can approve. Palantir calls this Ontology-Augmented Generation (OAG). This skill does the same thing
with a plain `ontology.yaml` file in the repo.

Background and sources: `references/palantir-method.md`. Full file format: `references/schema.md`.

## When an `ontology.yaml` already exists

Run the **Ground** loop below for every question or change in that domain. Load the compact view first:

```bash
uv run skills/ontology/scripts/ontology.py context ontology.yaml
```

(Use the script path relative to where this skill is installed, e.g. `~/.claude/skills/ontology/scripts/ontology.py`.)

## Mode 1 — Build an ontology

Goal: a small, correct `ontology.yaml`. Ten accurate object types beat fifty guessed ones.

1. **Find the sources of truth.** Read what already defines the domain: DB schema / migrations, ORM models,
   API types, CSV headers, docs, glossaries. Note which system owns each field. Never model from memory.
2. **List the nouns.** Each real-world thing people talk about and act on becomes an object type
   (`Customer`, `Ticket`, `Shipment`). For each: `primary_key`, `title_property`, typed `properties`, and
   `source` (table, file, endpoint). Mark properties `required` only if the source guarantees them.
3. **List the links.** How objects relate, with cardinality (`one_to_one`, `one_to_many`, `many_to_many`) and
   the property that joins them (`via`).
4. **List the verbs.** Every write the AI may ever do becomes an action type: `parameters`, `preconditions`
   (plain-language rules that must hold before it runs), `edits` (exactly which objects/properties change),
   `side_effects` (emails, webhooks), and `requires_approval`. If a write is not listed, the AI cannot do it.
5. **List the functions.** Anything with a correct answer the model could get wrong — totals, SLAs, prices,
   dates, scores, forecasts — becomes a function with `inputs`, `output`, and `implementation` (a file path,
   SQL, or command). The model calls these instead of computing in its head.
6. **Write the glossary.** Map the words people actually use ("account", "client", "org") to one canonical
   type or property. This is what stops the model from treating synonyms as different things.
   While you're at it, mark each property `cardinality: many` if it holds a list, and
   `stale_after_days: N` if its real-world value changes over time.
7. **Validate** and fix every error:
   ```bash
   uv run skills/ontology/scripts/ontology.py validate ontology.yaml
   ```
8. **Show the user** the `context` output and ask them to confirm the meanings. People must approve what each
   term means; the ontology is only as good as that sign-off.

Start from `templates/ontology.yaml`. A full worked example lives in `examples/support-desk/` in the repo.

## Mode 2 — Ground (the OAG loop)

Use for every answer or change in a modeled domain.

1. **Resolve terms.** Map each noun in the request to an object type, property, or link using the glossary.
   If a term maps to nothing, stop and say so (see Mode 3). Don't guess.
2. **Retrieve real objects.** Fetch them from the declared `source` (query the DB, read the file, call the
   API). Use only properties that exist in the ontology. Every fact you state should trace to an object you
   actually fetched — cite it as `Type:primary_key` (e.g. `Ticket:T-1042`). If a property has
   `stale_after_days` and the value hasn't been confirmed within that window, say it may be outdated
   and check before relying on it.
3. **Traverse links** instead of guessing relationships. "Customer's open tickets" = follow
   `customer_tickets`, then filter by `status`.
4. **Compute with functions.** For any number, date, ranking, or rule check that has a declared function,
   run it and report its output. If no function exists for a calculation that matters, write a small script,
   show it, and propose adding it as a function.
5. **Answer.** Separate what came from objects (cited), what came from functions (named), and what is your
   own interpretation (labeled as such).
6. **Change things only through actions.** To modify data, pick a declared action type, fill its parameters,
   check every precondition against fetched objects, and show the user the exact edits and side effects.
   If `requires_approval: true`, wait for an explicit yes before running it. Never write to data with
   anything other than a declared action. If the needed verb doesn't exist, propose a new action type.
7. **Log it.** After running an action, report what changed (`Type:id property old → new`).

## Mode 3 — Evolve

The ontology grows with use. When you hit a gap — a term not in the glossary, a property the source has
but the ontology lacks, a write nobody declared, a calculation done by hand twice — don't improvise.
Propose an edit to `ontology.yaml` (show the diff in plain words first), get approval, then validate.

## Mode 4 — Evaluate

Ontology work should be measured, like Palantir's AIP Evals. Keep `ontology.evals.yaml` next to the
ontology: questions with expected answers, the objects they should cite, and actions that must or must not
be proposed. After changing the ontology or prompts, rerun the questions through the Ground loop and
compare. See `references/schema.md` for the format, then:

```bash
uv run skills/ontology/scripts/ontology.py evals ontology.yaml ontology.evals.yaml
```

That checks the evals file is consistent with the ontology (every cited type, property, action, and
function exists). Scoring the answers themselves is done by running each question and comparing.

## Rules

- No fact without a fetched object or a function output behind it.
- No write without a declared action. No approval-required action without a yes.
- No math in your head when a function exists.
- One canonical name per concept; synonyms live in the glossary.
- Unknown term, missing property, or missing verb: flag it and propose an ontology edit.
