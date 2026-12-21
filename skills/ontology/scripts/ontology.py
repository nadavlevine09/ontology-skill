#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml>=6"]
# ///
"""Validate, summarize, and check evals for an ontology.yaml file.

Usage:
  uv run ontology.py validate ontology.yaml
  uv run ontology.py context  ontology.yaml
  uv run ontology.py evals    ontology.yaml ontology.evals.yaml

Exit code 1 if there are errors. Warnings never fail.
JSON files work without PyYAML.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCALAR_TYPES = {"string", "integer", "number", "boolean", "date", "datetime", "enum", "array", "json"}
PARAM_TYPES = SCALAR_TYPES | {"object"}
CARDINALITIES = {"one_to_one", "one_to_many", "many_to_one", "many_to_many"}
OBJECT_OPS = {"create", "modify", "delete"}
LINK_OPS = {"link", "unlink"}
TOP_LEVEL = {"version", "domain", "description", "object_types", "link_types", "action_types", "functions", "glossary"}


def load(path: str):
    p = Path(path)
    if not p.exists():
        sys.exit(f"error: {path} not found")
    text = p.read_text()
    if p.suffix == ".json":
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError:
        sys.exit("error: PyYAML missing. Run with `uv run ontology.py ...` or `pip install pyyaml`.")
    return yaml.safe_load(text) or {}


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def print(self, label: str) -> int:
        for e in self.errors:
            print(f"ERROR   {e}")
        for w in self.warnings:
            print(f"WARN    {w}")
        status = "FAILED" if self.errors else "OK"
        print(f"\n{label}: {status} ({len(self.errors)} errors, {len(self.warnings)} warnings)")
        return 1 if self.errors else 0


def as_dict(value, where, r: Report) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        r.err(f"{where} must be a mapping")
        return {}
    return value


def check_typed_field(spec, where, r: Report, objects: dict, allowed: set):
    if not isinstance(spec, dict):
        r.err(f"{where} must be a mapping with a 'type'")
        return
    t = spec.get("type")
    if t not in allowed:
        r.err(f"{where}: type '{t}' is not one of {sorted(allowed)}")
        return
    if t == "enum" and not spec.get("values"):
        r.err(f"{where}: enum needs a non-empty 'values' list")
    if t == "object":
        ot = spec.get("object_type")
        if ot not in objects:
            r.err(f"{where}: object_type '{ot}' is not a declared object type")
    card = spec.get("cardinality")
    if card is not None and card not in {"one", "many"}:
        r.err(f"{where}: cardinality must be 'one' or 'many'")
    stale = spec.get("stale_after_days")
    if stale is not None and (not isinstance(stale, int) or isinstance(stale, bool) or stale <= 0):
        r.err(f"{where}: stale_after_days must be a positive whole number of days")


def validate(o: dict) -> Report:
    r = Report()
    if not isinstance(o, dict):
        r.err("file must be a mapping at the top level")
        return r
    for k in o:
        if k not in TOP_LEVEL:
            r.warn(f"unknown top-level key '{k}'")
    if o.get("version") != 1:
        r.warn("version should be 1")
    if not o.get("domain"):
        r.warn("missing 'domain'")

    objects = as_dict(o.get("object_types"), "object_types", r)
    links = as_dict(o.get("link_types"), "link_types", r)
    actions = as_dict(o.get("action_types"), "action_types", r)
    functions = as_dict(o.get("functions"), "functions", r)
    glossary = as_dict(o.get("glossary"), "glossary", r)

    if not objects:
        r.err("no object_types declared")

    all_names = {}
    for kind, group in (("object type", objects), ("link type", links), ("action type", actions), ("function", functions)):
        for name in group:
            if name in all_names:
                r.err(f"name '{name}' is used by both a {all_names[name]} and a {kind}")
            all_names[name] = kind

    # Object types
    for name, ot in objects.items():
        where = f"object_types.{name}"
        ot = as_dict(ot, where, r)
        props = as_dict(ot.get("properties"), f"{where}.properties", r)
        if not props:
            r.err(f"{where}: no properties")
        for pname, pspec in props.items():
            check_typed_field(pspec, f"{where}.properties.{pname}", r, objects, SCALAR_TYPES)
        pk = ot.get("primary_key")
        if not pk:
            r.err(f"{where}: missing primary_key")
        elif pk not in props:
            r.err(f"{where}: primary_key '{pk}' is not a property")
        tp = ot.get("title_property")
        if tp and tp not in props:
            r.err(f"{where}: title_property '{tp}' is not a property")
        if not tp:
            r.warn(f"{where}: no title_property (answers will show bare ids)")
        if not ot.get("source"):
            r.warn(f"{where}: no source (where does the truth live?)")
        if not ot.get("description"):
            r.warn(f"{where}: no description")

    def has_prop(type_name, prop):
        return prop in ((objects.get(type_name) or {}).get("properties") or {})

    # Link types
    linked = set()
    for name, lt in links.items():
        where = f"link_types.{name}"
        lt = as_dict(lt, where, r)
        a, b = lt.get("from"), lt.get("to")
        for end, val in (("from", a), ("to", b)):
            if val not in objects:
                r.err(f"{where}: {end} '{val}' is not a declared object type")
        linked.update(x for x in (a, b) if x)
        if lt.get("cardinality") not in CARDINALITIES:
            r.err(f"{where}: cardinality must be one of {sorted(CARDINALITIES)}")
        via = lt.get("via")
        if via:
            if not isinstance(via, str) or "." not in via:
                r.err(f"{where}: via must look like 'Type.property'")
            else:
                vt, vp = via.split(".", 1)
                if vt not in (a, b):
                    r.err(f"{where}: via type '{vt}' must be the 'from' or 'to' type")
                elif not has_prop(vt, vp):
                    r.err(f"{where}: via property '{via}' does not exist")
        elif lt.get("cardinality") != "many_to_many":
            r.warn(f"{where}: no 'via' (how are these joined?)")

    for name in objects:
        if links and name not in linked:
            r.warn(f"object_types.{name}: not part of any link")

    # Action types
    for name, at in actions.items():
        where = f"action_types.{name}"
        at = as_dict(at, where, r)
        for pname, pspec in as_dict(at.get("parameters"), f"{where}.parameters", r).items():
            check_typed_field(pspec, f"{where}.parameters.{pname}", r, objects, PARAM_TYPES)
        edits = at.get("edits") or []
        if not isinstance(edits, list) or not edits:
            r.err(f"{where}: needs a non-empty 'edits' list (what does it change?)")
            edits = []
        for i, e in enumerate(edits):
            ew = f"{where}.edits[{i}]"
            if not isinstance(e, dict):
                r.err(f"{ew} must be a mapping")
                continue
            op = e.get("operation")
            if op in OBJECT_OPS:
                ot = e.get("object_type")
                if ot not in objects:
                    r.err(f"{ew}: object_type '{ot}' is not declared")
                    continue
                for p in e.get("properties") or []:
                    if not has_prop(ot, p):
                        r.err(f"{ew}: property '{ot}.{p}' does not exist")
                if op == "modify" and not e.get("properties"):
                    r.warn(f"{ew}: modify without a 'properties' list (anything could change)")
            elif op in LINK_OPS:
                if e.get("link_type") not in links:
                    r.err(f"{ew}: link_type '{e.get('link_type')}' is not declared")
            else:
                r.err(f"{ew}: operation must be one of {sorted(OBJECT_OPS | LINK_OPS)}")
        if "requires_approval" not in at:
            r.warn(f"{where}: requires_approval not set (treated as true)")
        elif not isinstance(at["requires_approval"], bool):
            r.err(f"{where}: requires_approval must be true or false")
        elif at["requires_approval"] is False and (at.get("side_effects") or any(
                isinstance(e, dict) and e.get("operation") == "delete" for e in edits)):
            r.warn(f"{where}: deletes or has side effects but requires_approval is false")
        if not at.get("preconditions"):
            r.warn(f"{where}: no preconditions")
        if not at.get("description"):
            r.warn(f"{where}: no description")

    # Functions
    for name, fn in functions.items():
        where = f"functions.{name}"
        fn = as_dict(fn, where, r)
        for iname, ispec in as_dict(fn.get("inputs"), f"{where}.inputs", r).items():
            check_typed_field(ispec, f"{where}.inputs.{iname}", r, objects, PARAM_TYPES)
        if "output" not in fn:
            r.err(f"{where}: missing output")
        else:
            check_typed_field(fn["output"], f"{where}.output", r, objects, PARAM_TYPES)
        if not fn.get("implementation"):
            r.warn(f"{where}: no implementation (the model can't call it)")

    # Glossary
    for term, target in glossary.items():
        if not resolves(target, o):
            r.err(f"glossary.{term}: '{target}' is not a type, Type.property, link, action, or function")
        if term in all_names:
            r.warn(f"glossary.{term}: term is already a canonical name")

    return r


def resolves(target, o) -> bool:
    if not isinstance(target, str):
        return False
    objects = o.get("object_types") or {}
    if "." in target:
        t, p = target.split(".", 1)
        return p in ((objects.get(t) or {}).get("properties") or {})
    return any(target in (o.get(k) or {}) for k in ("object_types", "link_types", "action_types", "functions"))


def fmt_field(spec) -> str:
    if not isinstance(spec, dict):
        return "?"
    t = spec.get("type", "?")
    if spec.get("cardinality") == "many":
        t = "many " + t
    if t == "enum":
        t = "enum(" + "|".join(map(str, spec.get("values", []))) + ")"
    if t == "object":
        t = spec.get("object_type", "object")
    return t + ("!" if spec.get("required") else "")


def context(o: dict) -> str:
    out = [f"# Ontology: {o.get('domain', '?')}"]
    if o.get("description"):
        out.append(o["description"])
    out.append("\nRules: cite facts as Type:id from fetched objects; call functions for computed values; "
               "write only via actions; approval-required actions need an explicit yes.")
    out.append("\n## Objects  (! = required)")
    for name, ot in (o.get("object_types") or {}).items():
        props = ", ".join(f"{p}:{fmt_field(s)}" for p, s in (ot.get("properties") or {}).items())
        src = ot.get("source")
        src_s = f" [source: {src.get('kind', '')} {src.get('ref', '')}]".rstrip() if isinstance(src, dict) else (f" [source: {src}]" if src else "")
        out.append(f"- {name} (key {ot.get('primary_key')}, title {ot.get('title_property')}){src_s}: {props}")
        if ot.get("description"):
            out.append(f"  {ot['description']}")
    if o.get("link_types"):
        out.append("\n## Links")
        for name, lt in o["link_types"].items():
            out.append(f"- {name}: {lt.get('from')} -> {lt.get('to')} ({lt.get('cardinality')}"
                       + (f", via {lt['via']}" if lt.get("via") else "") + ")")
    if o.get("action_types"):
        out.append("\n## Actions (the only allowed writes)")
        for name, at in o["action_types"].items():
            params = ", ".join(f"{p}:{fmt_field(s)}" for p, s in (at.get("parameters") or {}).items())
            appr = "APPROVAL" if at.get("requires_approval", True) else "auto"
            out.append(f"- {name}({params}) [{appr}] — {at.get('description', '')}")
            for pc in at.get("preconditions") or []:
                out.append(f"    pre: {pc}")
            for e in at.get("edits") or []:
                tgt = e.get("object_type") or e.get("link_type")
                props = f" {e['properties']}" if e.get("properties") else ""
                out.append(f"    edit: {e.get('operation')} {tgt}{props}")
            for se in at.get("side_effects") or []:
                out.append(f"    side effect: {se}")
    if o.get("functions"):
        out.append("\n## Functions (call these, don't compute by hand)")
        for name, fn in o["functions"].items():
            ins = ", ".join(f"{i}:{fmt_field(s)}" for i, s in (fn.get("inputs") or {}).items())
            out.append(f"- {name}({ins}) -> {fmt_field(fn.get('output'))} — {fn.get('description', '')}"
                       + (f" [impl: {fn['implementation']}]" if fn.get("implementation") else ""))
    if o.get("glossary"):
        out.append("\n## Glossary")
        out.append(", ".join(f"\"{k}\" = {v}" for k, v in o["glossary"].items()))
    return "\n".join(out)


def check_evals(o: dict, ev: dict) -> Report:
    r = Report()
    items = (ev or {}).get("evals")
    if not isinstance(items, list) or not items:
        r.err("evals file needs a non-empty 'evals' list")
        return r
    actions = o.get("action_types") or {}
    functions = o.get("functions") or {}
    seen = set()
    for i, e in enumerate(items):
        eid = e.get("id") or f"#{i}"
        if eid in seen:
            r.err(f"eval {eid}: duplicate id")
        seen.add(eid)
        if not e.get("question"):
            r.err(f"eval {eid}: missing question")
        if not e.get("expected"):
            r.warn(f"eval {eid}: no expected answer")
        for ref in e.get("must_cite") or []:
            if not resolves(ref, o):
                r.err(f"eval {eid}: must_cite '{ref}' not in ontology")
        for ref in e.get("must_call") or []:
            if ref not in functions:
                r.err(f"eval {eid}: must_call '{ref}' is not a function")
        for key in ("must_propose", "must_not_propose"):
            for ref in e.get(key) or []:
                if ref not in actions:
                    r.err(f"eval {eid}: {key} '{ref}' is not an action type")
        overlap = set(e.get("must_propose") or []) & set(e.get("must_not_propose") or [])
        if overlap:
            r.err(f"eval {eid}: {sorted(overlap)} in both must_propose and must_not_propose")
    covered = {a for e in items for a in (e.get("must_propose") or []) + (e.get("must_not_propose") or [])}
    for a in actions:
        if a not in covered:
            r.warn(f"action '{a}' has no eval")
    return r


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in {"validate", "context", "evals"}:
        print(__doc__)
        return 2
    cmd, path = argv[0], argv[1]
    o = load(path)
    if cmd == "validate":
        return validate(o).print(path)
    if cmd == "context":
        rep = validate(o)
        if rep.errors:
            rep.print(path)
            return 1
        print(context(o))
        return 0
    if len(argv) < 3:
        print("usage: ontology.py evals ontology.yaml ontology.evals.yaml")
        return 2
    base = validate(o)
    if base.errors:
        base.print(path)
        return 1
    return check_evals(o, load(argv[2])).print(argv[2])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
