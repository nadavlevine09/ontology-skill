# The Palantir Ontology method, and why it helps AI

## What Palantir means by "Ontology"

In Palantir Foundry, the Ontology is a semantic layer that sits on top of an organization's data and
turns tables into a model of the real world. It has a few building blocks:

| Palantir concept | What it is | In this skill |
|---|---|---|
| Object type | A real-world thing (aircraft, customer, order). Rows in a dataset become objects; columns become properties. | `object_types` |
| Property | A typed attribute of an object. | `properties` |
| Link type | A relationship between object types, usually joined on property values. | `link_types` |
| Action type | A single transaction that creates, edits, or deletes objects and links, with rules about who can run it and when. Can also call functions or external systems. | `action_types` |
| Function | Code-backed logic (calculations, models, optimizers) that reads objects and returns results. | `functions` |
| Interface / shared property | Common shapes reused across types. | (out of scope; use plain properties) |

Palantir describes the data as the **nouns** of the enterprise and actions as the **verbs**. Objects are a
governed view over source systems; the source systems usually stay authoritative for their own fields.

## Ontology-Augmented Generation (OAG)

Palantir's AIP (Artificial Intelligence Platform) runs LLMs on top of the Ontology. Palantir calls the
pattern **Ontology-Augmented Generation**: a broader version of RAG. Plain RAG fetches text chunks and
pastes them into the prompt. OAG gives the model:

1. **Typed objects** with defined meanings instead of raw column values or loose text.
2. **Links** so relationships come from the data, not from the model's guess.
3. **Deterministic tools** — forecasts, optimizers, business logic — so numbers come from code.
4. **Actions** that "close the loop" with source systems, so the model can propose real changes.

Around that, AIP adds:

- **Explicit tool scoping** (AIP Logic): the builder decides which objects, functions, and actions a given
  LLM step may use.
- **Human review**: recommendations and actions can be reviewed and edited before they take effect.
- **Evals** (AIP Evals): test suites for LLM-backed functions, so changes are measured.
- **Permissions**: the model sees and does only what the calling user is allowed to.

## Why this improves AI output

The failure modes it targets:

| Failure | Ontology fix |
|---|---|
| Model invents fields or entities | Only declared types/properties exist; answers cite fetched objects. |
| Synonyms treated as different things ("client" vs "customer") | One canonical type plus a glossary. |
| Guessed relationships | Follow declared links. |
| Wrong arithmetic, dates, business rules | Call functions instead of reasoning it out. |
| Unsafe or unexpected writes | Writes only via declared actions with preconditions and approval. |
| Silent regressions after prompt changes | Evals tied to the ontology. |

## Evidence (as of late 2026)

Evidence is promising but mostly preprints and vendor-adjacent; treat numbers as directional.

- **Ontology-checked SPARQL (data.world, 2024).** Validating LLM-generated queries against an ontology and
  having the LLM repair them raised question-answering accuracy to about 72%. Company-affiliated.
  https://arxiv.org/pdf/2405.11706
- **Ontology-coupled enterprise agents (preprint, 2026).** 1,800 runs across five industries and three LLMs;
  ontology-grounded agents beat ungrounded ones on metric accuracy, regulatory compliance, and role
  consistency, with the biggest gains where the model's built-in knowledge is weakest. Single author.
  https://arxiv.org/html/2604.00555v1
- **Industrial asset operations (preprint, 2026).** On AssetOpsBench scenarios: tool-augmented LLM baseline
  ~65%, LLM-written Cypher over a knowledge graph ~82–83%, deterministic graph handlers ~99%. The lesson:
  much of the gain comes from the structured layer itself, which is the argument for functions over
  free-form reasoning. https://arxiv.org/html/2605.26874
- **OaK / dynamic ontology for agents (preprint, Aug 2026).** Building task-specific ontologies and
  knowledge graphs improved agents on TravelPlanner, CRMArenaPro, and ToolQA.
  https://www.alphaxiv.org/abs/2608.22974
- **Palantir itself** publishes no measured hallucination benchmarks for AIP; its claims are architectural.

## Sources

- Palantir docs — Ontology overview: https://palantir.com/docs/foundry/ontology/overview/
- Palantir docs — Core concepts: https://palantir.com/docs/foundry/ontology/core-concepts/
- Palantir docs — Why create an Ontology?: https://www.palantir.com/docs/foundry/ontology/why-ontology
- Palantir docs — Action types: https://www.palantir.com/docs/foundry/action-types/overview/index.html
- Palantir docs — Ontology-augmented generation: https://www.palantir.com/docs/foundry/ontology/ontology-augmented-generation/
- Palantir docs — AIP: https://www.palantir.com/docs/foundry/aip
- Palantir blog — Building with AIP: Data tools for RAG / OAG: https://blog.palantir.com/building-with-palantir-aip-data-tools-for-rag-oag-b3b509c8b0f3
- Commentary — Inside Palantir AIP (Towards AI): https://pub.towardsai.net/inside-palantir-aip-how-the-worlds-most-controversial-ai-platform-actually-works-9ec5b7a6c05a

This project is independent and not affiliated with or endorsed by Palantir Technologies.
