# `ontology.yaml` format

One file describes one domain. Keep it in the repo root (or next to the code it describes) and commit it.

```yaml
version: 1
domain: Support desk                 # short name
description: Customer support tickets, customers, and agents.

object_types:                        # the nouns
  Customer:
    description: A paying or free account that can open tickets.
    primary_key: id                  # must be a property below
    title_property: name             # human-readable label, must be a property below
    source: { kind: postgres, ref: public.customers }   # where the truth lives
    properties:
      id:    { type: string, required: true }
      name:  { type: string, required: true }
      tier:  { type: enum, values: [free, pro, enterprise] }
      created_at: { type: datetime, description: When the account was created. }

link_types:                          # relationships
  customer_tickets:
    from: Customer
    to: Ticket
    cardinality: one_to_many         # one_to_one | one_to_many | many_to_one | many_to_many
    via: Ticket.customer_id          # the joining property, on either end
    description: Tickets opened by this customer.

action_types:                        # the only writes the AI may do
  escalate_ticket:
    description: Raise a ticket to urgent and page on-call.
    parameters:
      ticket: { type: object, object_type: Ticket, required: true }
      reason: { type: string, required: true }
    preconditions:                   # plain-language rules, checked against fetched objects
      - ticket.status is not "closed"
      - ticket.priority is not already "urgent"
    edits:                           # exactly what changes
      - { object_type: Ticket, operation: modify, properties: [priority, escalated_at] }
    side_effects:
      - "Posts to the #on-call Slack channel"
    requires_approval: true          # default true if omitted (validator warns)
    implementation: scripts/actions/escalate.py   # optional: how to actually run it

functions:                           # deterministic logic the model must call, not imitate
  sla_due_at:
    description: When the ticket breaches SLA, based on tier and priority.
    inputs:
      ticket: { type: object, object_type: Ticket }
    output: { type: datetime }
    implementation: scripts/functions/sla.py

glossary:                            # words people use -> canonical names
  client: Customer
  account: Customer
  severity: Ticket.priority
  their tickets: customer_tickets
```

## Types

Properties, parameters, inputs, and outputs use one of:

`string`, `integer`, `number`, `boolean`, `date`, `datetime`, `enum` (needs `values`), `array`
(optional `items`), `json`, and — for parameters, inputs, and outputs only — `object` (needs
`object_type`).

## Cardinality

Any property may set `cardinality: one` (default) or `cardinality: many`. It says whether a new value
**replaces** the old one (where someone lives, a ticket's status) or is **added** next to it (skills,
tags, allergies). Agents that write facts should use it to decide what a new value supersedes, instead
of guessing from how similar two sentences look.

```yaml
location: { type: string }                       # one: a move replaces the old city
skills:   { type: array, cardinality: many }     # many: a new skill is added
```

## Staleness

Facts about the real world expire. Any property may set `stale_after_days: N`: after N days without
being restated or reconfirmed, agents should treat the value as possibly outdated and check it before
relying on it, instead of stating it as current. Leave it off for values that don't change (names,
birthdays, past awards).

```yaml
location: { type: string, stale_after_days: 180 }   # re-check where someone lives every ~6 months
status:   { type: string, stale_after_days: 30 }    # application status moves fast
name:     { type: string }                          # never goes stale
```

## Edit operations

`create`, `modify`, `delete` (need `object_type`; `properties` must exist on it), and `link`, `unlink`
(need `link_type`).

## Glossary targets

A glossary value must be an object type (`Customer`), a property (`Ticket.priority`), a link type
(`customer_tickets`), an action type, or a function.

## `ontology.evals.yaml`

```yaml
evals:
  - id: sla-risk
    question: Which enterprise customers have tickets about to breach SLA?
    expected: Acme Corp (Ticket:T-1042, due in 40 minutes).
    must_cite: [Customer, Ticket, Customer.tier]      # types/properties the answer must use
    must_call: [sla_due_at]                           # functions that must be called
    must_propose: []                                  # actions that must be proposed
    must_not_propose: [close_ticket]                  # actions that must not be proposed
```

`ontology.py evals` checks that every name referenced here exists in the ontology. Running the questions
and grading answers against `expected` is done by the agent following the Ground loop.
