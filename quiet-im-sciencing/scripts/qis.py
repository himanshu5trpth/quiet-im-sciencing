#!/usr/bin/env python3
"""Quiet, I'm Sciencing: local coordination records, evidence gates, and portable exports.

This runtime records agent work. It does not run models or wake sleeping agents.
An authorized host adapter must deliver notifications through its own agent API.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import datetime as dt
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import uuid
import hashlib
import subprocess
import shutil

VERSION = "0.2.0"
SCHEMA_VERSION = "0.2.0"
SCHEMA_VERSION = "0.1.0"
ROLES = {
    "proof-before-done": {"name": "Proof Checker", "job": "Checks the result before calling the task done."},
    "token-saver": {"name": "Penny Pincher", "job": "Cuts repeated context and tool calls while keeping required checks."},
    "anti-lazy-agent": {"name": "Finish Line", "job": "Finds unfinished work and keeps the task moving."},
    "hallucination-guard": {"name": "Fact Detective", "job": "Checks claims, citations, and API details against evidence."},
    "context-keeper": {"name": "Memory Keeper", "job": "Preserves goals, decisions, constraints, and next steps."},
    "research-to-code": {"name": "Paper Builder", "job": "Turns published methods into implementations and tests."},
    "explain-anything": {"name": "Plain Speaker", "job": "Explains ideas with simple words and worked examples."},
    "zero-regression": {"name": "Change Watch", "job": "Checks that a change preserves existing behavior."},
}
ROLE_EXAMPLES = {
    "proof-before-done": "Run a parser test and read its result before marking the fix complete.",
    "token-saver": "Read the needed function and its tests instead of loading the whole repository again.",
    "anti-lazy-agent": "Notice that the requested export is missing and finish it before closing the task.",
    "hallucination-guard": "Open a cited paper and check whether its passage supports the claim.",
    "context-keeper": "Save the user's no-research-run rule so the next agent does not start experiments.",
    "research-to-code": "Turn one algorithm step into code and check it with a small input.",
    "explain-anything": "Explain a hyperedge as one group that can contain three or more related items.",
    "zero-regression": "After fixing a missing-field error, check that valid inputs still work.",
}
for _module, _example in ROLE_EXAMPLES.items():
    ROLES[_module]["example"] = _example
CONTEXT = {"@version": 1.1, "@vocab": "urn:quiet-im-sciencing:vocab:",
           "prov": "http://www.w3.org/ns/prov#", "members": {"@type": "@id", "@container": "@set"}}
CONTEXT.update({key: {"@type": "@id"} for key in ("owner", "task", "check", "sender", "recipient", "replyTo", "message", "subject")})
CONTEXT.update({key: {"@type": "@id", "@container": "@set"} for key in ("dependencies", "checks", "evidence", "sources")})
LEGACY_CONTEXT = copy.deepcopy(CONTEXT)
CONTEXT.update({key: {"@type": "@id"} for key in ("hypothesis", "claim", "analysis")})
CONTEXT.update({key: {"@type": "@id", "@container": "@set"} for key in ("hypotheses", "claims", "inputs")})
COLLECTIONS = ("agents", "tasks", "checks", "evidence", "messages", "notifications", "notes", "hyperedges", "sources", "claims", "checkpoints", "nodes", "searches", "hypotheses", "analyses", "events")
HYPOTHESIS_OUTCOMES = ("supported", "contradicted", "inconclusive")


class FrameworkError(ValueError):
    pass


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def ident(kind):
    return f"urn:qis:{kind}:{uuid.uuid4().hex}"


def record(type_name, **fields):
    return {"@id": ident(type_name.lower()), "@type": type_name, "createdAt": now(), **fields}


def new_state(goal=None):
    stamp = now()
    return {"@context": CONTEXT, "@id": ident("run"), "schemaVersion": SCHEMA_VERSION,
            "revision": 0, "createdAt": stamp, "updatedAt": stamp,
            "goal": {"state": "known" if goal else "unknown", "value": goal},
            "config": {"humanCheckpoints": True, "notificationRetries": 3, "maxReplyDepth": 12,
                       "mode": "auto", "selectedModule": None, "deadline": None, "budgetUsd": None},
            "ontology": {"types": ["Agent", "Task", "Check", "Evidence", "Message", "Hyperedge", "Note"],
                         "domain": {"state": "unknown", "value": None},
                         "concepts": {"state": "not-collected", "value": []},
                         "scope": {"state": "unknown", "value": None}},
            **{key: [] for key in COLLECTIONS}}


def find(state, collection, identifier):
    for item in state[collection]:
        if item["@id"] == identifier:
            return item
    raise FrameworkError(f"Unknown {collection} ID: {identifier}")


def agent(state, identifier):
    if not identifier or not identifier.strip():
        raise FrameworkError("Agent name must not be empty.")
    for item in state["agents"]:
        if item["@id"] == identifier or item["name"] == identifier:
            return item["@id"]
    item = record("Agent", name=identifier, status="registered")
    state["agents"].append(item)
    return item["@id"]


def event(state, kind, subject, summary, data=None):
    item = record("Event", kind=kind, subject=subject, summary=summary,
                  at=now(), data=copy.deepcopy(data or {}),
                  snapshot={key: copy.deepcopy(state[key]) for key in COLLECTIONS if key != "events"})
    state["events"].append(item)


@contextlib.contextmanager
def lock(path, timeout=5):
    """Exclusive file creation. Never remove another process's stale-looking lock."""
    path = Path(str(path) + ".lock")
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise FrameworkError(f"Workspace locked: {path}. Check the writer before removing an abandoned lock.")
            time.sleep(0.02)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(str(os.getpid()))
        yield
    finally:
        path.unlink(missing_ok=True)


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load(path):
    try:
        state = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise FrameworkError("Workspace missing. Run init first.")
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise FrameworkError(f"Cannot parse workspace: {exc}")
    if isinstance(state, dict):
        # Additive compatibility for early development workspaces.
        state.setdefault("nodes", [])
        state.setdefault("searches", [])
        state.setdefault("hypotheses", [])
        state.setdefault("analyses", [])
        if state.get("@context") == LEGACY_CONTEXT:
            # Only migrate the exact known context, never an arbitrary remote context.
            state["@context"] = copy.deepcopy(CONTEXT)
            state.setdefault("migrations", []).append({"at": now(), "kind": "structured-research-v1",
                                                       "reason": "Add explicit hypothesis and analysis ID relations"})
    errors = validate(state)
    if errors:
        raise FrameworkError("Invalid workspace: " + "; ".join(errors))
    return state


def validate(state):
    errors = []
    if not isinstance(state, dict):
        return ["Document must be an object."]
    if state.get("schemaVersion") != SCHEMA_VERSION:
        errors.append("Unsupported schemaVersion.")
    if state.get("@context") != CONTEXT:
        errors.append("Unexpected JSON-LD context.")
    if not isinstance(state.get("revision"), int) or state.get("revision", -1) < 0:
        errors.append("revision must be a nonnegative integer.")
    for key in COLLECTIONS:
        if not isinstance(state.get(key), list):
            errors.append(f"{key} must be a list.")
    if errors:
        return errors
    expected = {"agents": {"name": str, "status": str},
                "tasks": {"owner": str, "title": str, "status": str, "dependencies": list, "checks": list},
                "checks": {"task": str, "title": str, "status": str, "evidence": list},
                "evidence": {"location": str, "summary": str},
                "messages": {"sender": str, "recipient": str, "body": str, "status": str},
                "notifications": {"message": str, "recipient": str, "attempts": int, "status": str},
                "hyperedges": {"title": str, "members": list},
                "sources": {"title": str, "location": str, "locator": str},
                "claims": {"body": str, "sources": list, "verificationState": str},
                "checkpoints": {"question": str, "kind": str, "status": str},
                "notes": {"body": str, "kind": str, "sources": list},
                "nodes": {"@type": str, "title": str, "body": str, "references": list},
                "searches": {"provider": str, "query": str, "restrictions": str, "access": str},
                "hypotheses": {"title": str, "statement": str, "claim": str, "status": str,
                               "sources": list, "assumptions": list, "limitations": list, "tests": list, "history": list},
                "analyses": {"question": str, "method": str, "inputs": list, "sources": list, "comparisons": list,
                             "assumptions": list, "limitations": list, "hypotheses": list, "claims": list,
                             "checks": list, "findings": list, "evidence": list, "status": str, "history": list},
                "events": {"kind": str, "at": str, "snapshot": dict}}
    for collection, fields in expected.items():
        for item in state[collection]:
            if not isinstance(item, dict):
                errors.append(f"Invalid {collection} record.")
                continue
            for field, field_type in fields.items():
                if not isinstance(item.get(field), field_type):
                    errors.append(f"Invalid {collection}.{field}.")
            for field in ("members", "dependencies", "checks", "evidence", "sources", "references", "hypotheses", "claims", "inputs"):
                if isinstance(item.get(field), list) and any(not isinstance(x, str) for x in item[field]):
                    errors.append(f"Invalid {collection}.{field} ID list.")
    if not isinstance(state.get("config"), dict):
        errors.append("config must be an object.")
    if errors:
        return errors
    ids = {}
    for key in COLLECTIONS:
        for item in state[key]:
            if not isinstance(item, dict) or not isinstance(item.get("@id"), str):
                errors.append(f"Invalid record in {key}.")
                continue
            if item["@id"] in ids:
                errors.append("Duplicate ID: " + item["@id"])
            ids[item["@id"]] = key
    def ref(value, kind, label):
        if ids.get(value) != kind:
            errors.append(f"Broken {label}: {value}")
    for item in state["tasks"]:
        if not isinstance(item, dict):
            continue
        ref(item.get("owner"), "agents", "task owner")
        if item.get("status") not in ("pending", "working", "completed", "blocked"):
            errors.append("Invalid task status.")
        for value in item.get("dependencies", []):
            ref(value, "tasks", "dependency")
        for value in item.get("checks", []):
            ref(value, "checks", "acceptance check")
            found = next((c for c in state["checks"] if isinstance(c, dict) and c.get("@id") == value), None)
            if found and found.get("task") != item.get("@id"):
                errors.append("Acceptance check belongs to another task.")
        if item.get("status") == "completed":
            try:
                ready(state, item, verify_artifacts=False)
            except FrameworkError as exc:
                errors.append(str(exc))
    for item in state["checks"]:
        if not isinstance(item, dict):
            continue
        ref(item.get("task"), "tasks", "check task")
        if item.get("status") not in ("pending", "passed", "failed", "blocked", "not-applicable"):
            errors.append("Invalid check status.")
        if item.get("status") == "passed" and not item.get("evidence"):
            errors.append("Passed check needs evidence.")
        if item.get("status") == "not-applicable" and not item.get("reason"):
            errors.append("Not-applicable check needs a reason.")
        for value in item.get("evidence", []):
            ref(value, "evidence", "check evidence")
    for item in state["evidence"]:
        if isinstance(item, dict) and (not item.get("location") or not item.get("summary")):
            errors.append("Evidence needs a location and summary.")
    for item in state["sources"]:
        if isinstance(item, dict) and (not item.get("location") or not item.get("title")):
            errors.append("Source needs location and title.")
    for item in state["claims"]:
        if not isinstance(item, dict):
            continue
        if item.get("verificationState") not in ("unverified", "supported", "contested", "refuted"):
            errors.append("Invalid claim verificationState.")
        if item.get("verificationState") == "supported" and not item.get("sources"):
            errors.append("Supported claim needs sources.")
        for value in item.get("sources", []):
            ref(value, "sources", "claim source")
    for item in state["checkpoints"]:
        if isinstance(item, dict):
            if item.get("task"):
                ref(item["task"], "tasks", "checkpoint task")
            if item.get("status") not in ("pending", "resolved", "deferred"):
                errors.append("Invalid checkpoint status.")
    for item in state["messages"]:
        if not isinstance(item, dict):
            continue
        ref(item.get("sender"), "agents", "message sender")
        ref(item.get("recipient"), "agents", "message recipient")
        if item.get("status") not in ("unread", "acknowledged", "working", "completed", "blocked"):
            errors.append("Invalid message status.")
        if item.get("replyTo"):
            ref(item["replyTo"], "messages", "reply")
        if item.get("task"):
            ref(item["task"], "tasks", "message task")
    for item in state["notes"]:
        if item.get("task"):
            ref(item["task"], "tasks", "note task")
        for source_id in item.get("sources", []):
            ref(source_id, "sources", "note source")
    for item in state["nodes"]:
        for reference in item["references"]:
            if reference not in ids:
                errors.append("Unknown entity reference: " + reference)
        if item.get("task"):
            ref(item["task"], "tasks", "entity task")
    for item in state["notifications"]:
        if isinstance(item, dict):
            ref(item.get("message"), "messages", "notification message")
            ref(item.get("recipient"), "agents", "notification recipient")
            if not isinstance(item.get("attempts"), int) or item.get("attempts", -1) < 0:
                errors.append("Invalid notification attempt count.")
    for item in state["hyperedges"]:
        if not isinstance(item, dict):
            continue
        members = item.get("members", [])
        if len(set(members)) != len(members) or len(members) < 2:
            errors.append("Hyperedge needs at least two distinct members.")
        for member in members:
            if member not in ids:
                errors.append("Unknown hyperedge member: " + str(member))
    for item in state["hypotheses"]:
        ref(item["claim"], "claims", "hypothesis claim")
        for source_id in item["sources"]:
            ref(source_id, "sources", "hypothesis source")
        if item["status"] not in ("proposed", "planned", "tested", *HYPOTHESIS_OUTCOMES):
            errors.append("Invalid hypothesis status.")
        if item["status"] != "proposed":
            try:
                validate_plan(state, item)
            except (FrameworkError, KeyError, TypeError) as exc:
                errors.append("Invalid hypothesis plan: " + str(exc))
        if item["status"] in ("tested", *HYPOTHESIS_OUTCOMES):
            try:
                hypothesis_tests_ready(state, item, verify_artifacts=False)
            except (FrameworkError, KeyError, TypeError) as exc:
                errors.append("Invalid hypothesis tests: " + str(exc))
        if item.get("analysis"):
            ref(item["analysis"], "analyses", "hypothesis analysis")
        if item["status"] in HYPOTHESIS_OUTCOMES:
            try:
                outcome_ready(state, item, item.get("analysis"), verify_artifacts=False)
            except (FrameworkError, KeyError, TypeError) as exc:
                errors.append("Invalid hypothesis outcome: " + str(exc))
    for item in state["analyses"]:
        if item["status"] not in ("draft", "completed"):
            errors.append("Invalid analysis status.")
        for field, kind in (("sources", "sources"), ("hypotheses", "hypotheses"), ("claims", "claims"), ("checks", "checks"), ("evidence", "evidence")):
            for identifier in item[field]:
                ref(identifier, kind, "analysis " + field)
        for identifier in item["inputs"]:
            if identifier not in ids:
                errors.append("Unknown analysis input: " + identifier)
        if item["status"] == "completed":
            try:
                analysis_ready(state, item, verify_artifacts=False)
            except (FrameworkError, KeyError, TypeError) as exc:
                errors.append("Invalid completed analysis: " + str(exc))
    # A recursive dependency chain must never make a task depend on itself.
    tasks = {x["@id"]: x for x in state["tasks"] if isinstance(x, dict) and "@id" in x}
    def visit(key, trail):
        if key in trail:
            return True
        return any(visit(dep, trail | {key}) for dep in tasks.get(key, {}).get("dependencies", []) if dep in tasks)
    if any(visit(key, set()) for key in tasks):
        errors.append("Cyclic task dependencies.")
    config = state.get("config", {})
    if not isinstance(config.get("humanCheckpoints"), bool):
        errors.append("humanCheckpoints must be boolean.")
    if not isinstance(config.get("notificationRetries"), int) or config.get("notificationRetries", 0) < 1:
        errors.append("notificationRetries must be positive.")
    if not isinstance(config.get("maxReplyDepth"), int) or config.get("maxReplyDepth", 0) < 1:
        errors.append("maxReplyDepth must be positive.")
    if config.get("mode") not in ("auto", "single", "all"):
        errors.append("Invalid module mode.")
    if config.get("mode") == "single" and not config.get("selectedModule"):
        errors.append("Single mode needs selectedModule.")
    return errors


def ready(state, task, verify_artifacts=True):
    if not task.get("checks"):
        raise FrameworkError("Completion refused: define acceptance checks first.")
    for dependency in task.get("dependencies", []):
        if find(state, "tasks", dependency)["status"] != "completed":
            raise FrameworkError("Completion refused: dependency incomplete.")
    for check_id in task["checks"]:
        check = find(state, "checks", check_id)
        if check["status"] not in ("passed", "not-applicable"):
            raise FrameworkError("Completion refused: acceptance checks are unresolved.")
        if check["status"] == "passed" and not check.get("evidence"):
            raise FrameworkError("Completion refused: missing evidence.")
        if check["status"] == "passed" and verify_artifacts:
            observed = [find(state, "evidence", e) for e in check.get("evidence", [])
                        if find(state, "evidence", e).get("observed")]
            if observed:
                proof = observed[-1]
                path = Path(proof["location"])
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != proof.get("sha256"):
                    raise FrameworkError("Completion refused: recorded check output is missing or changed.")
    if task.get("permissionRequired") and not task.get("permissionGranted"):
        raise FrameworkError("Completion refused: required permission is missing.")
    if any(c.get("task") == task["@id"] and c.get("status") == "pending" for c in state["checkpoints"]):
        raise FrameworkError("Completion refused: a required checkpoint is unresolved.")
    if any(c.get("task") == task["@id"] and c.get("kind") in ("permission", "essential-input")
           and c.get("outcome") == "rejected" for c in state["checkpoints"]):
        raise FrameworkError("Completion refused: a required decision was rejected.")
    if any(m.get("task") == task["@id"] and m.get("requiresAction", True) and m["status"] != "completed" for m in state["messages"]):
        raise FrameworkError("Completion refused: a task request is unresolved.")
    if any(n.get("task") == task["@id"] and n["kind"] in ("disagreement", "blocker") and not n.get("resolved") for n in state["notes"]):
        raise FrameworkError("Completion refused: a disagreement or blocker is unresolved.")


def research_history(item, action, reason):
    item['history'].append({'at': now(), 'action': action, 'reason': reason})
    item['updatedAt'] = now()


def validate_plan(state, hypothesis):
    plan = hypothesis.get('plan')
    if not isinstance(plan, dict) or any(not isinstance(plan.get(k), str) or not plan[k].strip() for k in ('prediction', 'method', 'criterion', 'falsifier')):
        raise FrameworkError('A test plan needs a prediction, method, decision criterion, and falsifier.')
    if not hypothesis['tests']:
        raise FrameworkError('Link at least one acceptance check to the test plan.')
    for check_id in hypothesis['tests']:
        find(state, 'checks', check_id)


def checked_evidence(state, check_ids, verify_artifacts=True):
    proofs = []
    if not check_ids:
        raise FrameworkError('Research conclusions require executed checks.')
    for check_id in check_ids:
        check = find(state, 'checks', check_id)
        if check['status'] != 'passed':
            raise FrameworkError('Research measurement checks must pass before interpretation.')
        evidence = [find(state, 'evidence', x) for x in check['evidence']]
        observed = [e for e in evidence if e.get('observed') and e.get('execution', {}).get('exitCode') == 0]
        if not observed:
            raise FrameworkError('A manually reported check cannot substitute for executed research evidence.')
        proof = observed[-1]
        if verify_artifacts:
            path = Path(proof['location'])
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != proof.get('sha256'):
                raise FrameworkError('Executed evidence is missing or changed.')
        proofs.append(proof['@id'])
    return proofs


def hypothesis_tests_ready(state, hypothesis, verify_artifacts=True):
    validate_plan(state, hypothesis)
    proofs = checked_evidence(state, hypothesis['tests'], verify_artifacts)
    if any(find(state, 'evidence', value)['createdAt'] < hypothesis['plan']['plannedAt'] for value in proofs):
        raise FrameworkError('Run the measurement again after this test plan was saved.')
    return proofs


def analysis_ready(state, analysis, verify_artifacts=True):
    if not analysis['question'].strip() or not analysis['method'].strip() or not analysis['findings']:
        raise FrameworkError('Analysis needs a question, method, and findings.')
    if not analysis['inputs'] or not analysis['limitations']:
        raise FrameworkError('Analysis needs linked inputs and an explicit limitation.')
    proofs = checked_evidence(state, analysis['checks'], verify_artifacts)
    if not set(proofs).issubset(set(analysis['evidence'])):
        raise FrameworkError('Analysis evidence no longer matches the current executed checks.')
    for hypothesis_id in analysis['hypotheses']:
        hypothesis = find(state, 'hypotheses', hypothesis_id)
        if not set(hypothesis['tests']).issubset(set(analysis['checks'])):
            raise FrameworkError('Analysis must cover every linked hypothesis test.')
        if hypothesis['claim'] not in analysis['claims']:
            raise FrameworkError('Analysis must include the claim for its linked hypothesis.')
    return proofs


def outcome_ready(state, hypothesis, analysis_id, verify_artifacts=True):
    hypothesis_tests_ready(state, hypothesis, verify_artifacts)
    analysis = find(state, 'analyses', analysis_id)
    if analysis['status'] != 'completed' or hypothesis['@id'] not in analysis['hypotheses']:
        raise FrameworkError('Outcome needs a completed analysis linked to this hypothesis.')
    analysis_ready(state, analysis, verify_artifacts)
    if hypothesis['claim'] not in analysis['claims']:
        raise FrameworkError('Hypothesis and analysis must refer to the same claim.')
    return analysis


def invalidate_research(state, check_ids=None, reason='Supporting evidence changed'):
    changed = set(check_ids or [])
    affected = set()
    for analysis in state.get('analyses', []):
        if changed.intersection(analysis['checks']) and analysis['status'] == 'completed':
            analysis['status'] = 'draft'
            research_history(analysis, 'reopened', reason)
            affected.add(analysis['@id'])
    for hypothesis in state.get('hypotheses', []):
        if changed.intersection(hypothesis['tests']) or hypothesis.get('analysis') in affected:
            if hypothesis['status'] not in ('proposed', 'planned'):
                hypothesis.update(status='planned', analysis=None, conclusion=None)
                research_history(hypothesis, 'reopened', reason)
                find(state, 'claims', hypothesis['claim'])['verificationState'] = 'unverified'


def add_task(state, title, owner, dependencies=None, checks=None, permission=False):
    for dependency in dependencies or []:
        find(state, "tasks", dependency)
    item = record("Task", title=title, owner=agent(state, owner), status="pending",
                  dependencies=dependencies or [], checks=[], permissionRequired=permission,
                  permissionGranted=False)
    state["tasks"].append(item)
    for text in checks or []:
        check = record("Check", task=item["@id"], title=text, status="pending", evidence=[], reason=None)
        state["checks"].append(check)
        item["checks"].append(check["@id"])
    event(state, "task-created", item["@id"], title, item)
    return item


def check_task(state, task_id, check_id, status, location=None, summary=None, reason=None):
    task = find(state, "tasks", task_id)
    check = find(state, "checks", check_id)
    if check["task"] != task_id or check_id not in task["checks"]:
        raise FrameworkError("Check does not belong to this task.")
    if status == "passed" and (not location or not summary):
        raise FrameworkError("A passed check needs --evidence and --summary. Evidence is a record, not a truth guarantee.")
    if status in ("not-applicable", "blocked", "failed") and not reason:
        raise FrameworkError("This check status needs --reason.")
    invalidate_research(state, check_ids={check_id}, reason=reason or "Supporting check changed")
    if location:
        proof = record("Evidence", location=location, summary=summary or reason,
                       task=task_id, check=check_id, recordedBy="coordinator")
        state["evidence"].append(proof)
        check["evidence"].append(proof["@id"])
    check.update(status=status, reason=reason, updatedAt=now())
    if status not in ("passed", "not-applicable") and task["status"] == "completed":
        task["status"] = "working"
        # Reopen completed consumers whose assumptions no longer hold.
        changed = {task_id}
        while True:
            reopened = {t["@id"] for t in state["tasks"] if t["status"] == "completed" and changed.intersection(t["dependencies"])}
            if not reopened:
                break
            for candidate in state["tasks"]:
                if candidate["@id"] in reopened:
                    candidate["status"] = "working"
                    for dependent_check in candidate["checks"]:
                        invalidate_research(state, {dependent_check}, 'Upstream evidence changed')
                        stale = find(state, "checks", dependent_check)
                        stale.update(status="pending", reason="Upstream evidence changed", updatedAt=now())
            changed |= reopened
    event(state, "check-updated", check_id, check["title"], check)
    return check


def send(state, sender, recipient, body, reply_to=None, task_id=None):
    if not body.strip():
        raise FrameworkError("Message body must not be empty.")
    sender_id, recipient_id = agent(state, sender), agent(state, recipient)
    if task_id:
        find(state, "tasks", task_id)
    if reply_to:
        original = find(state, "messages", reply_to)
        if original["recipient"] != sender_id or original["sender"] != recipient_id:
            raise FrameworkError("Reply sender and recipient must match the original message.")
        if original["status"] not in ("acknowledged", "working"):
            raise FrameworkError("Acknowledge a request before replying.")
        cursor, depth, seen = original, 1, set()
        while cursor.get("replyTo"):
            if cursor["@id"] in seen:
                raise FrameworkError("Cyclic reply chain.")
            seen.add(cursor["@id"])
            depth += 1
            cursor = find(state, "messages", cursor["replyTo"])
        if depth > state["config"]["maxReplyDepth"]:
            raise FrameworkError("Reply chain limit reached. Coordinator review is required.")
        original.update(status="completed", updatedAt=now())
    message = record("Message", sender=sender_id, recipient=recipient_id, body=body,
                     status="unread", replyTo=reply_to, task=task_id,
                     requiresAction=not bool(reply_to))
    state["messages"].append(message)
    state["notifications"].append(record("Notification", message=message["@id"], recipient=recipient_id,
                                          status="pending", attempts=0, lastAttemptAt=None,
                                          deliveryMode="host-adapter-required"))
    event(state, "message-sent", message["@id"], "Inbox item queued", message)
    return message


def transition_message(state, message_id, recipient, status):
    message = find(state, "messages", message_id)
    recipient_id = next((x["@id"] for x in state["agents"] if x["@id"] == recipient or x["name"] == recipient), None)
    if recipient_id != message["recipient"]:
        raise FrameworkError("Only the addressed recipient can acknowledge or work on a message.")
    if status == "acknowledged" and message["status"] in ("acknowledged", "working", "completed"):
        return message
    if status == "working" and message["status"] == "working":
        return message
    allowed = {"acknowledged": ("unread",), "working": ("acknowledged",)}
    if message["status"] not in allowed[status]:
        raise FrameworkError(f"Cannot change message from {message['status']} to {status}.")
    message.update(status=status, updatedAt=now())
    if status == "acknowledged":
        for notification in state["notifications"]:
            if notification["message"] == message_id:
                notification["status"] = "acknowledged"
    event(state, "message-" + status, message_id, status, message)
    return message


def pending_notifications(state, retry=False):
    result = []
    limit = state["config"]["notificationRetries"]
    for notification in state["notifications"]:
        message = find(state, "messages", notification["message"])
        if message["status"] != "unread":
            continue
        if retry and notification["attempts"] < limit:
            notification.update(attempts=notification["attempts"] + 1, lastAttemptAt=now(), status="dispatch-required")
            event(state, "notification-attempt", notification["@id"], "Host delivery still required", notification)
        if notification["attempts"] >= limit:
            notification["status"] = "unacknowledged"
        result.append(copy.deepcopy(notification))
    return result


def export_html(state, template, output):
    template = Path(template).read_text(encoding="utf-8")
    if template.count("__RUN_DATA__") != 1:
        raise FrameworkError("Dashboard template must contain exactly one __RUN_DATA__ marker.")
    data = json.dumps(state, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    atomic_write(output, template.replace("__RUN_DATA__", data))


def export_project(state, template, project, workspace):
    folder = project.resolve() / "quiet-im-sciencing"
    if (folder/"SKILL.md").exists() or (folder/"plugin.json").exists() or (folder/"scripts/qis.py").exists():
        raise FrameworkError("Choose an export project outside the plugin source or installation directory.")
    paths = [folder/"dashboard.html", folder/"run.jsonld", folder/"README.md", folder/"assets/logo.png"]
    if workspace.resolve() in [p.resolve() for p in paths]:
        raise FrameworkError("Project export cannot overwrite its live workspace. Keep live state outside the export folder.")
    export_html(state, template, paths[0])
    atomic_write(paths[1], json.dumps(state, indent=2) + "\n")
    atomic_write(paths[2], "# Quiet, I'm Sciencing\n\nOpen dashboard.html in a browser. It shows a saved run in dark mode.\n\nrun.jsonld contains the same saved records. assets/logo.png is the plugin logo.\n\nThis folder is an export, not a live agent monitor. Export again to update it.\n")
    logo = Path(__file__).resolve().parents[1]/"assets/logo.png"
    if logo.is_file():
        paths[3].parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(logo, paths[3])
    return folder


def delivery_packet(state, message_id):
    message = find(state, "messages", message_id)
    recipient = find(state, "agents", message["recipient"])
    return {"messageId": message_id, "recipient": recipient["name"],
            "host": recipient.get("host"), "hostAgentId": recipient.get("hostAgentId"),
            "body": message["body"], "task": message.get("task"),
            "acknowledgementCommand": ["ack", message_id, "--agent", recipient["@id"]],
            "requiresHostDelivery": True}


def execute_check(args):
    """Execute outside the workspace lock, then commit only against unchanged state."""
    command = list(args.argv)
    if command and command[0] == "--":
        command.pop(0)
    if not command:
        raise FrameworkError("run-check needs a command after --.")
    if not 0 < args.timeout <= 3600:
        raise FrameworkError("Timeout must be between 0 and 3600 seconds.")
    with lock(args.state):
        state = load(args.state)
        task = find(state, "tasks", args.task_id)
        check = find(state, "checks", args.check_id)
        if check["task"] != task["@id"]:
            raise FrameworkError("Check does not belong to this task.")
        if task.get("permissionRequired") and not task.get("permissionGranted"):
            raise FrameworkError("Required permission is missing. Check command was not executed.")
        if any(c.get("task") == task["@id"] and (c.get("status") == "pending" or c.get("outcome") == "rejected")
               for c in state["checkpoints"]):
            raise FrameworkError("Resolve required checkpoints before executing a check.")
        for dependency in task["dependencies"]:
            if find(state, "tasks", dependency)["status"] != "completed":
                raise FrameworkError("Complete dependencies before running this check.")
        revision = state["revision"]
    if args.dry_run:
        return {"command": command, "cwd": str(args.cwd.resolve()), "dryRun": True}
    started = now()
    timed_out = False
    try:
        result = subprocess.run(command, cwd=args.cwd, shell=False, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=args.timeout)
        exit_code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        stdout = stdout.decode("utf-8", "replace") if isinstance(stdout, bytes) else stdout
        stderr = stderr.decode("utf-8", "replace") if isinstance(stderr, bytes) else stderr
    except OSError as exc:
        exit_code, stdout, stderr = None, "", str(exc)
    run_id = uuid.uuid4().hex
    artifact = args.state.resolve().parent / "check-results" / (run_id + ".json")
    report = {"command": command, "cwd": str(args.cwd.resolve()), "startedAt": started,
              "finishedAt": now(), "exitCode": exit_code, "timedOut": timed_out,
              "stdout": stdout, "stderr": stderr, "task": args.task_id, "check": args.check_id}
    atomic_write(artifact, json.dumps(report, indent=2) + "\n")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    with lock(args.state):
        state = load(args.state)
        stale = state["revision"] != revision
        passed = exit_code == 0 and not timed_out and not stale
        status = "pending" if stale else "passed" if passed else "failed"
        check_task(state, args.task_id, args.check_id, status, str(artifact),
                   f"Observed exit {exit_code}; timeout={timed_out}; stale={stale}",
                   "Workspace changed during execution; rerun check" if stale else None if passed else "Command failed or timed out")
        proof = state["evidence"][-1]
        proof.update(sha256=digest, execution=report, observed=True)
        event(state, "check-executed", args.check_id, "Observed command output recorded", proof)
        state["revision"] += 1
        state["updatedAt"] = now()
        errors = validate(state)
        if errors:
            raise FrameworkError("Check result rejected: " + "; ".join(errors))
        atomic_write(args.state, json.dumps(state, indent=2) + "\n")
    return {"status": status, "exitCode": exit_code, "timedOut": timed_out,
            "artifact": str(artifact), "sha256": digest, "stale": stale}


def parser():
    root = argparse.ArgumentParser(description="Quiet, I'm Sciencing — receipts before victory laps. Stores work; does not run agents.")
    root.add_argument("--version", action="version", version=VERSION)
    root.add_argument("--state", type=Path, default=Path("workspace.jsonld"), help="Canonical workspace JSON-LD path")
    root.add_argument("--verbose", action="store_true", help="Print operation and revision metadata")
    root.add_argument("--dry-run", action="store_true", help="Compute changes without saving files")
    root.add_argument("--format", choices=("json", "text"), default="json")
    root.add_argument("--output", type=Path, help="Write command result; export writes HTML here")
    commands = root.add_subparsers(dest="command", required=True)
    p = commands.add_parser("init", help="Create an empty workspace")
    p.add_argument("--goal")
    p.add_argument("--demo", action="store_true", help="Add explicitly labelled synthetic example records")
    p = commands.add_parser("task", help="Assign a task and its acceptance checks")
    p.add_argument("title")
    p.add_argument("--owner", required=True)
    p.add_argument("--depends", action="append", default=[])
    p.add_argument("--check", action="append", default=[], help="Acceptance criterion; repeat for multiple criteria")
    p.add_argument("--permission-required", action="store_true")
    p = commands.add_parser("agent", help="Register an agent name for the host adapter")
    p.add_argument("name")
    p.add_argument("--role", choices=tuple(ROLES))
    commands.add_parser("roles", help="List agent role names and their jobs")
    p.add_argument("--host", choices=("codex", "claude", "agy", "other"))
    p.add_argument("--host-id", help="Actual native agent ID returned by the host")
    p = commands.add_parser("dispatch", help="Prepare native delivery packets without claiming delivery")
    p.add_argument("--agent", help="Limit to one registered recipient name or ID")
    p = commands.add_parser("delivery", help="Record the observed outcome of a host notification call")
    p.add_argument("message_id")
    p.add_argument("--status", choices=("delivered", "failed"), required=True)
    p.add_argument("--receipt", required=True, help="Host call result or failure reference")
    p = commands.add_parser("status", help="Set task activity; completion still requires complete")
    p.add_argument("task_id")
    p.add_argument("--owner", required=True)
    p.add_argument("--status", choices=("pending", "working", "blocked"), required=True)
    p.add_argument("--reason")
    p = commands.add_parser("run-check", help="Execute a check command and record observed output")
    p.add_argument("task_id")
    p.add_argument("check_id")
    p.add_argument("--cwd", type=Path, default=Path.cwd())
    p.add_argument("--timeout", type=float, default=60)
    p.add_argument("argv", nargs=argparse.REMAINDER, help="Command and arguments after --; no shell interpolation")
    p = commands.add_parser("check", help="Record a check result and evidence")
    p.add_argument("task_id")
    p.add_argument("check_id")
    p.add_argument("--status", required=True, choices=("pending", "passed", "failed", "blocked", "not-applicable"))
    p.add_argument("--evidence", help="Artifact path or source URL with evidence locator")
    p.add_argument("--summary")
    p.add_argument("--reason")
    p = commands.add_parser("complete", help="Complete a task only when required checks pass")
    p.add_argument("task_id")
    p = commands.add_parser("send", help="Queue a request and a persistent notification")
    p.add_argument("--sender", required=True)
    p.add_argument("--recipient", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--task", help="Task waiting for this request to complete")
    p = commands.add_parser("inbox", help="Read an agent inbox")
    p.add_argument("agent")
    p.add_argument("--all", action="store_true", help="Include completed messages")
    for name in ("ack", "work"):
        p = commands.add_parser(name, help="Acknowledge or start work on an inbox item")
        p.add_argument("message_id")
        p.add_argument("--agent", required=True)
    p = commands.add_parser("reply", help="Complete a request and queue its reply")
    p.add_argument("message_id")
    p.add_argument("--agent", required=True)
    p.add_argument("--body", required=True)
    p = commands.add_parser("notifications", help="List notifications for delivery by the host adapter")
    p.add_argument("--retry", action="store_true", help="Record bounded dispatch attempts; this does not contact agents")
    commands.add_parser("validate", help="Check record integrity and completion gates")
    p = commands.add_parser("export", help="Export a portable interactive HTML snapshot")
    p.add_argument("--template", type=Path, default=Path(__file__).resolve().parents[1] / "assets" / "dashboard.html")
    p.add_argument("--project", type=Path, help="Create quiet-im-sciencing/dashboard.html and supporting files inside this project")
    p = commands.add_parser("config", help="Set optional human checkpoints or notification attempts")
    p.add_argument("--human-checkpoints", choices=("on", "off"))
    p.add_argument("--notification-retries", type=int)
    p.add_argument("--mode", choices=("auto", "single", "all"))
    p.add_argument("--module", help="Selected module for single mode")
    p.add_argument("--deadline", help="ISO 8601 deadline including timezone")
    p.add_argument("--budget-usd", type=float)
    p = commands.add_parser("note", help="Record a finding, decision, disagreement, blocker, or hypothesis")
    p.add_argument("body")
    p.add_argument("--kind", choices=("finding", "decision", "disagreement", "blocker", "hypothesis"), default="finding")
    p.add_argument("--source", action="append", default=[])
    p.add_argument("--task")
    p = commands.add_parser("resolve-note", help="Resolve a recorded blocker or disagreement with evidence")
    p.add_argument("note_id")
    p.add_argument("--resolution", required=True)
    p.add_argument("--evidence", required=True)
    p = commands.add_parser("invalidate", help="Reopen task checks and affected completed consumers")
    p.add_argument("task_id")
    p.add_argument("--reason", required=True)
    p = commands.add_parser("hyperedge", help="Connect two or more records as one group")
    p.add_argument("title")
    p.add_argument("--member", action="append", required=True)
    p = commands.add_parser("source", help="Record a source and its locator")
    p.add_argument("title")
    p.add_argument("--location", required=True)
    p.add_argument("--locator", required=True, help="Page, section, passage, line, or timestamp")
    p = commands.add_parser("entity", help="Record a requirement, concept, file, change, decision, hypothesis, or experiment")
    p.add_argument("title")
    p.add_argument("--kind", choices=("Requirement", "Concept", "File", "Change", "Decision", "Hypothesis", "Experiment", "Rule"), required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--ref", action="append", default=[])
    p.add_argument("--task")
    p = commands.add_parser("query", help="Record an actual literature search, including access limits")
    p.add_argument("query")
    p.add_argument("--provider", required=True)
    p.add_argument("--restrictions", default="None recorded")
    p.add_argument("--access", choices=("results-only", "abstract", "full-text", "failed"), required=True)
    p = commands.add_parser("setup", help="Fill known project ontology fields without inventing missing values")
    p.add_argument("--domain")
    p.add_argument("--scope")
    p.add_argument("--term", action="append")
    commands.add_parser("handoff", help="Return a resumable project summary and unresolved work")
    p = commands.add_parser("claim", help="Record a claim and linked sources")
    p.add_argument("body")
    p.add_argument("--source", action="append", default=[])
    p.add_argument("--status", choices=("unverified", "supported", "contested", "refuted"), default="unverified")
    p = commands.add_parser("checkpoint", help="Record an optional human decision or required permission/input")
    p.add_argument("question")
    p.add_argument("--task")
    p.add_argument("--kind", choices=("optional", "permission", "essential-input"), default="optional")
    p = commands.add_parser("resolve", help="Record an externally obtained checkpoint decision")
    p.add_argument("checkpoint_id")
    p.add_argument("--decision", required=True)
    p.add_argument("--evidence", required=True, help="Actual user message or approval reference; never fabricate")
    p.add_argument("--outcome", choices=("approved", "rejected", "answered"), default="answered")
    p = commands.add_parser('hypothesis', help='Propose a falsifiable idea linked to a claim')
    p.add_argument('title'); p.add_argument('--statement', required=True); p.add_argument('--claim', required=True)
    p.add_argument('--source', action='append', default=[]); p.add_argument('--assumption', action='append', default=[])
    p.add_argument('--limitation', action='append', default=[])
    p = commands.add_parser('plan-test', help='Save predictions and decision rules before testing')
    p.add_argument('hypothesis_id'); p.add_argument('--prediction', required=True); p.add_argument('--method', required=True)
    p.add_argument('--criterion', required=True); p.add_argument('--falsifier', required=True)
    p.add_argument('--check', action='append', required=True); p.add_argument('--reason', default='Initial prospective plan')
    p = commands.add_parser('mark-tested', help='Confirm that planned measurements executed successfully')
    p.add_argument('hypothesis_id')
    p = commands.add_parser('analysis', help='Create structured analysis with evidence and limitations')
    p.add_argument('question'); p.add_argument('--method', required=True)
    for flag in ('input', 'source', 'comparison', 'assumption', 'limitation', 'hypothesis', 'claim', 'check', 'finding'):
        p.add_argument('--'+flag, action='append', default=[])
    p = commands.add_parser('finish-analysis', help='Complete an analysis after its evidence checks')
    p.add_argument('analysis_id')
    p = commands.add_parser('amend-analysis', help='Reopen an analysis and its dependent conclusions')
    p.add_argument('analysis_id'); p.add_argument('--reason', required=True); p.add_argument('--finding', action='append', required=True)
    p = commands.add_parser('conclude', help='Interpret a tested hypothesis without confusing execution and truth')
    p.add_argument('hypothesis_id'); p.add_argument('--analysis', required=True)
    p.add_argument('--outcome', choices=HYPOTHESIS_OUTCOMES, required=True); p.add_argument('--reason', required=True)
    commands.add_parser('research', help='Read hypotheses and analyses without changing them')
    return root


def apply(state, args):
    command = args.command
    if command == 'hypothesis':
        claim = find(state, 'claims', args.claim)
        for source_id in args.source: find(state, 'sources', source_id)
        item = record('Hypothesis', title=args.title, statement=args.statement, claim=claim['@id'],
                      sources=args.source, assumptions=args.assumption, limitations=args.limitation,
                      status='proposed', tests=[], plan=None, analysis=None, conclusion=None, history=[])
        research_history(item, 'proposed', 'Idea recorded before test planning')
        state['hypotheses'].append(item); event(state,'hypothesis-proposed',item['@id'],args.title,item); return item
    if command == 'plan-test':
        item = find(state,'hypotheses',args.hypothesis_id)
        if item['status'] not in ('proposed','planned'):
            invalidate_research(state, set(item['tests']), args.reason)
        item.update(plan={**{k:getattr(args,k) for k in ('prediction','method','criterion','falsifier')},'plannedAt':now()},tests=args.check,
                    status='planned',analysis=None,conclusion=None)
        validate_plan(state,item); research_history(item,'planned',args.reason)
        find(state,'claims',item['claim'])['verificationState']='unverified'
        event(state,'test-planned',item['@id'],args.prediction,item); return item
    if command == 'mark-tested':
        item = find(state,'hypotheses',args.hypothesis_id)
        if item['status'] != 'planned': raise FrameworkError('Plan the hypothesis test before marking it tested.')
        hypothesis_tests_ready(state,item); item['status']='tested'; research_history(item,'tested','Executed measurements inspected')
        event(state,'hypothesis-tested',item['@id'],item['title'],item); return item
    if command == 'analysis':
        all_ids={x['@id'] for key in COLLECTIONS for x in state[key]}
        if any(x not in all_ids for x in args.input): raise FrameworkError('Analysis inputs must link existing records.')
        for field,collection in (('source','sources'),('hypothesis','hypotheses'),('claim','claims'),('check','checks')):
            for value in getattr(args,field): find(state,collection,value)
        proofs=[]
        for check_id in args.check:
            proofs.extend(find(state,'checks',check_id)['evidence'])
        item=record('Analysis',title=args.question,question=args.question,method=args.method,inputs=args.input,
                    sources=args.source,comparisons=args.comparison,assumptions=args.assumption,limitations=args.limitation,
                    hypotheses=args.hypothesis,claims=args.claim,checks=args.check,findings=args.finding,
                    evidence=list(dict.fromkeys(proofs)),status='draft',history=[])
        research_history(item,'draft','Analysis recorded'); state['analyses'].append(item)
        event(state,'analysis-created',item['@id'],args.question,item); return item
    if command == 'finish-analysis':
        item=find(state,'analyses',args.analysis_id); analysis_ready(state,item); item['status']='completed'
        research_history(item,'completed','Executed evidence and scope checked')
        event(state,'analysis-completed',item['@id'],item['question'],item); return item
    if command == 'amend-analysis':
        item=find(state,'analyses',args.analysis_id)
        invalidate_research(state,set(item['checks']),args.reason); item.update(status='draft',findings=args.finding,
            evidence=[proof for cid in item['checks'] for proof in find(state,'checks',cid)['evidence']])
        research_history(item,'amended',args.reason); event(state,'analysis-amended',item['@id'],args.reason,item); return item
    if command == 'conclude':
        item=find(state,'hypotheses',args.hypothesis_id)
        if item['status'] != 'tested': raise FrameworkError('Run the planned tests before interpreting the hypothesis.')
        analysis=outcome_ready(state,item,args.analysis)
        item.update(status=args.outcome,analysis=analysis['@id'],conclusion=args.reason)
        research_history(item,args.outcome,args.reason)
        claim=find(state,'claims',item['claim'])
        claim['verificationState']={'supported':'supported','contradicted':'refuted','inconclusive':'contested'}[args.outcome]
        event(state,'hypothesis-concluded',item['@id'],args.reason,item); return item
    if command == 'research': return {'hypotheses':state['hypotheses'],'analyses':state['analyses']}
    if command == "entity":
        if args.task:
            find(state, "tasks", args.task)
        all_ids = {x["@id"] for key in COLLECTIONS for x in state[key]}
        if any(value not in all_ids for value in args.ref):
            raise FrameworkError("Entity references must point to existing records.")
        item = record(args.kind, title=args.title, body=args.body, references=args.ref,
                      task=args.task, verificationState="proposed" if args.kind == "Hypothesis" else "unverified")
        state["nodes"].append(item)
        event(state, "entity-created", item["@id"], args.title, item)
        return item
    if command == "query":
        item = record("Search", provider=args.provider, query=args.query, restrictions=args.restrictions,
                      access=args.access, searchedAt=now())
        state["searches"].append(item)
        event(state, "query-recorded", item["@id"], args.provider, item)
        return item
    if command == "setup":
        for field in ("domain", "scope"):
            value = getattr(args, field)
            if value is not None:
                state["ontology"][field] = {"state": "known", "value": value}
        if args.term is not None:
            state["ontology"]["concepts"] = {"state": "known", "value": list(dict.fromkeys(args.term))}
        event(state, "ontology-updated", state["@id"], "Known domain fields recorded", state["ontology"])
        return state["ontology"]
    if command == "handoff":
        return {"runId": state["@id"], "revision": state["revision"], "goal": state["goal"],
                "ontology": state["ontology"], "config": state["config"],
                "hypotheses": state["hypotheses"], "analyses": state["analyses"],
                "hypotheses": state["hypotheses"], "analyses": state["analyses"],
                "openTasks": [t for t in state["tasks"] if t["status"] != "completed"],
                "unresolvedChecks": [c for c in state["checks"] if c["status"] not in ("passed", "not-applicable")],
                "openRequests": [m for m in state["messages"] if m["status"] != "completed" and m.get("requiresAction", True)],
                "decisions": [n for n in state["nodes"] if n["@type"] == "Decision"],
                "blockers": [n for n in state["notes"] if n["kind"] in ("blocker", "disagreement") and not n.get("resolved")],
                "pendingCheckpoints": [c for c in state["checkpoints"] if c["status"] == "pending"]}
    if command == "agent":
        agent_id = agent(state, args.name)
        result = find(state, "agents", agent_id)
        if args.role:
            result.update(role=ROLES[args.role]["name"], module=args.role,
                          description=ROLES[args.role]["job"], example=ROLES[args.role]["example"])
        if args.host or args.host_id:
            if not args.host or not args.host_id:
                raise FrameworkError("Bind an agent with both --host and --host-id.")
            result.update(host=args.host, hostAgentId=args.host_id)
        event(state, "agent-registered", agent_id, args.name, result)
        return result
    if command == "dispatch":
        packets = []
        for notification in state["notifications"]:
            message = find(state, "messages", notification["message"])
            recipient = find(state, "agents", message["recipient"])
            if message["status"] != "unread" or notification["attempts"] >= state["config"]["notificationRetries"]:
                continue
            if args.agent and args.agent not in (recipient["name"], recipient["@id"]):
                continue
            packet = delivery_packet(state, message["@id"])
            if not recipient.get("hostAgentId"):
                packet["blockedReason"] = "No native host agent binding. Polling is required."
            packets.append(packet)
        return packets
    if command == "delivery":
        message = find(state, "messages", args.message_id)
        notification = next(n for n in state["notifications"] if n["message"] == args.message_id)
        previous = next((r for r in notification.get("receipts", []) if r["reference"] == args.receipt), None)
        if previous:
            if previous["status"] != args.status:
                raise FrameworkError("A receipt cannot describe two different outcomes.")
            return notification
        if notification["attempts"] >= state["config"]["notificationRetries"]:
            raise FrameworkError("Notification retry limit reached.")
        notification.update(attempts=notification["attempts"] + 1, lastAttemptAt=now(),
                            status=args.status if message["status"] == "unread" else "acknowledged",
                            receipt=args.receipt, deliveryMode="host-receipt")
        notification.setdefault("receipts", []).append({"at": now(), "status": args.status, "reference": args.receipt})
        event(state, "delivery-recorded", notification["@id"], args.status, notification)
        return notification
    if command == "status":
        item = find(state, "tasks", args.task_id)
        owner = next((x["@id"] for x in state["agents"] if x["@id"] == args.owner or x["name"] == args.owner), None)
        if item["owner"] != owner:
            raise FrameworkError("Only the task owner can update activity.")
        if args.status == "blocked" and not args.reason:
            raise FrameworkError("Blocked status needs a reason.")
        if args.status == "working" and any(find(state, "tasks", d)["status"] != "completed" for d in item["dependencies"]):
            raise FrameworkError("Dependencies must complete before work starts.")
        item.update(status=args.status, reason=args.reason, updatedAt=now())
        event(state, "task-status", item["@id"], args.status, item)
        return item
    if command == "task":
        return add_task(state, args.title, args.owner, args.depends, args.check, args.permission_required)
    if command == "check":
        return check_task(state, args.task_id, args.check_id, args.status, args.evidence, args.summary, args.reason)
    if command == "complete":
        task = find(state, "tasks", args.task_id)
        ready(state, task)
        task.update(status="completed", completedAt=now())
        event(state, "task-completed", task["@id"], task["title"], task)
        return task
    if command == "send":
        return send(state, args.sender, args.recipient, args.body, task_id=args.task)
    if command == "inbox":
        agent_id = next((x["@id"] for x in state["agents"] if x["@id"] == args.agent or x["name"] == args.agent), None)
        if not agent_id:
            return []
        return [m for m in state["messages"] if m["recipient"] == agent_id and (args.all or m["status"] != "completed")]
    if command in ("ack", "work"):
        return transition_message(state, args.message_id, args.agent, "acknowledged" if command == "ack" else "working")
    if command == "reply":
        message = find(state, "messages", args.message_id)
        return send(state, args.agent, message["sender"], args.body, args.message_id, message.get("task"))
    if command == "notifications":
        return pending_notifications(state, args.retry)
    if command == "validate":
        return {"valid": not validate(state), "errors": validate(state), "revision": state["revision"]}
    if command == "config":
        if args.notification_retries is not None:
            if args.notification_retries < 1:
                raise FrameworkError("Notification retries must be positive.")
            state["config"]["notificationRetries"] = args.notification_retries
        if args.human_checkpoints:
            state["config"]["humanCheckpoints"] = args.human_checkpoints == "on"
        if args.mode:
            state["config"]["mode"] = args.mode
        if args.module:
            state["config"]["selectedModule"] = args.module
        if args.deadline:
            try:
                deadline = dt.datetime.fromisoformat(args.deadline)
                if deadline.tzinfo is None:
                    raise ValueError("timezone missing")
            except ValueError:
                raise FrameworkError("Deadline must be ISO 8601 with a timezone.")
            state["config"]["deadline"] = deadline.isoformat()
        if args.budget_usd is not None:
            if args.budget_usd < 0 or not __import__("math").isfinite(args.budget_usd):
                raise FrameworkError("Budget must be a finite nonnegative number.")
            state["config"]["budgetUsd"] = args.budget_usd
        event(state, "config-updated", state["@id"], "Optional checkpoints do not bypass permissions", state["config"])
        return state["config"]
    if command == "note":
        if args.task:
            find(state, "tasks", args.task)
        item = record("Note", kind=args.kind, body=args.body, sources=args.source,
                      task=args.task, resolved=False,
                      verificationState="unverified" if args.kind != "hypothesis" else "proposed")
        state["notes"].append(item)
        event(state, "note-created", item["@id"], args.kind, item)
        return item
    if command == "resolve-note":
        item = find(state, "notes", args.note_id)
        item.update(resolved=True, resolution=args.resolution, resolutionEvidence=args.evidence, resolvedAt=now())
        event(state, "note-resolved", item["@id"], args.resolution, item)
        return item
    if command == "invalidate":
        item = find(state, "tasks", args.task_id)
        for check_id in item["checks"]:
            check_task(state, args.task_id, check_id, "pending", reason=args.reason)
        item["status"] = "working"
        event(state, "task-invalidated", item["@id"], args.reason, item)
        return item
    if command == "hyperedge":
        members = list(dict.fromkeys(args.member))
        all_ids = {x["@id"] for key in COLLECTIONS for x in state[key]}
        if len(members) < 2 or any(x not in all_ids for x in members):
            raise FrameworkError("A hyperedge requires at least two distinct existing record IDs.")
        item = record("Hyperedge", title=args.title, members=members, status="active")
        state["hyperedges"].append(item)
        event(state, "hyperedge-created", item["@id"], args.title, item)
        return item
    if command == "source":
        item = record("Source", title=args.title, location=args.location, locator=args.locator, accessedAt=now())
        state["sources"].append(item)
        event(state, "source-created", item["@id"], args.title, item)
        return item
    if command == "claim":
        for source_id in args.source:
            find(state, "sources", source_id)
        if args.status == "supported" and not args.source:
            raise FrameworkError("Supported claims need at least one source. A link alone does not prove entailment.")
        item = record("Claim", body=args.body, sources=args.source, verificationState=args.status)
        state["claims"].append(item)
        event(state, "claim-created", item["@id"], args.status, item)
        return item
    if command == "checkpoint":
        if args.task:
            find(state, "tasks", args.task)
        status = "deferred" if args.kind == "optional" and not state["config"]["humanCheckpoints"] else "pending"
        item = record("Checkpoint", question=args.question, task=args.task, kind=args.kind,
                      status=status, decision=None, evidence=None)
        state["checkpoints"].append(item)
        if args.task and status == "pending":
            task = find(state, "tasks", args.task)
            task["status"] = "blocked"
        event(state, "checkpoint-created", item["@id"], args.question, item)
        return item
    if command == "resolve":
        item = find(state, "checkpoints", args.checkpoint_id)
        if item["status"] == "resolved":
            raise FrameworkError("Checkpoint already resolved.")
        if item["kind"] == "permission" and args.outcome == "answered":
            raise FrameworkError("A permission decision requires --outcome approved or rejected.")
        item.update(status="resolved", decision=args.decision, outcome=args.outcome, evidence=args.evidence, resolvedAt=now())
        # This is an audit record, not an authorization verifier. The host remains authoritative.
        if item.get("task") and item["kind"] == "permission":
            find(state, "tasks", item["task"])["permissionGranted"] = args.outcome == "approved"
        event(state, "checkpoint-resolved", item["@id"], args.decision, item)
        return item
    raise FrameworkError("Unsupported operation.")


def main(argv=None):
    args = parser().parse_args(argv)
    if args.command == "roles":
        print(json.dumps(ROLES, indent=2) if args.format == "json" else "\n".join(v["name"] + ": " + v["job"] + " Example: " + v["example"] for v in ROLES.values()))
        return 0
    mutating = args.command not in ("inbox", "validate", "export", "dispatch", "handoff", "research") and not (args.command == "notifications" and not args.retry)
    try:
        if args.output and args.output.resolve() == args.state.resolve():
            raise FrameworkError("Output cannot overwrite the workspace.")
        args.state.parent.mkdir(parents=True, exist_ok=True)
        if args.command == "run-check":
            result = execute_check(args)
            rendered = json.dumps(result, indent=2) if args.format == "json" else str(result)
            if args.output and not args.dry_run:
                atomic_write(args.output, rendered + "\n")
            print(rendered)
            return 0 if args.dry_run or result["status"] == "passed" else 2
        with lock(args.state):
            if args.command == "init":
                if args.state.exists():
                    raise FrameworkError("Workspace already exists. Choose another --state path.")
                state = new_state(args.goal)
                if args.demo:
                    state["demo"] = True
                    state["goal"] = {"state": "known", "value": "SYNTHETIC DEMO — investigate, implement, and verify a small change"}
                    a = add_task(state, "SYNTHETIC DEMO — inspect evidence", "researcher", checks=["Record a source passage"])
                    b = add_task(state, "SYNTHETIC DEMO — implement change", "builder", [a["@id"]], ["Run focused checks"])
                    c = add_task(state, "SYNTHETIC DEMO — independent review", "reviewer", [b["@id"]], ["Check requirements"])
                    send(state, "researcher", "builder", "SYNTHETIC DEMO — inspect the source before implementation.")
                    state["hyperedges"].append(record("Hyperedge", title="SYNTHETIC DEMO — shared investigation", members=[a["@id"], b["@id"], c["@id"], a["owner"], b["owner"]], status="active"))
                    event(state, "demo-ready", state["@id"], "SYNTHETIC DEMO — no real agent work was performed")
                result = state
            else:
                state = load(args.state)
                if args.command == "export":
                    if args.project and args.output:
                        raise FrameworkError("Choose --project or --output, not both.")
                    if not args.output and not args.project:
                        args.project = args.state.resolve().parent
                    if args.output and args.output.resolve() == args.state.resolve():
                        raise FrameworkError("Export cannot overwrite the workspace.")
                    if not args.dry_run:
                        if args.project:
                            export_project(state, args.template, args.project, args.state)
                        else:
                            export_html(state, args.template, args.output)
                    target = args.output or args.project.resolve()/"quiet-im-sciencing/dashboard.html"
                    result = {"output": str(target), "snapshotRevision": state["revision"], "live": False, "dryRun": args.dry_run}
                else:
                    result = apply(state, args)
            if mutating:
                errors = validate(state)
                if errors:
                    raise FrameworkError("Change rejected: " + "; ".join(errors))
                if not args.dry_run:
                    state["revision"] += 1
                    state["updatedAt"] = now()
                    atomic_write(args.state, json.dumps(state, indent=2, ensure_ascii=False) + "\n")
            if args.verbose:
                print(f"{args.command}: revision {state['revision']}; dry-run={args.dry_run}", file=sys.stderr)
            rendered = json.dumps(result, indent=2, ensure_ascii=False) if args.format == "json" else str(result)
            if args.output and args.command != "export" and not args.dry_run:
                if args.output.resolve() == args.state.resolve():
                    raise FrameworkError("Output cannot overwrite the workspace.")
                atomic_write(args.output, rendered + "\n")
            print(rendered)
            return 0
    except (FrameworkError, OSError, KeyError, TypeError) as exc:
        print(f"Quiet, I'm Sciencing: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
