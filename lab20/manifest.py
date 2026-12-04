"""Block 3.4 — build, validate and freeze baseline_manifest.yaml (Gate 4)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .common import BENCH_DIR, CONFIG, HARNESS_DIR, ROOT, SLICES, load_yaml
from .preflight import check_lockfile, sha256_file, tree_sha256, verify_checksums, verify_harness_pin, verify_pin

SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ICT = timezone(timedelta(hours=7))


def harness_commit_sha(path: Path = HARNESS_DIR) -> dict:
    """Commit SHA of the team harness.
    * inside a git work tree whose top level is this lab folder: ``git rev-parse HEAD`` + ``dirty`` =
      (``git status --porcelain -- <path>`` non-empty), source "git";
    * otherwise (e.g. a zip hand-out, or the lab unpacked inside some unrelated outer repository whose HEAD says
      nothing about this harness): sha1 of the tree_sha256 string of the harness folder, source "content-sha1",
      dirty False.
    Return {"sha": 40-hex, "source": ..., "dirty": bool}."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        if Path(top).resolve() != ROOT.resolve():
            raise subprocess.CalledProcessError(1, "git")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=path, capture_output=True,
                               text=True, check=True).stdout.strip() != ""
        if SHA1_RE.match(sha):
            return {"sha": sha, "source": "git", "dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        pass
    return {"sha": hashlib.sha1(tree_sha256(path).encode()).hexdigest(), "source": "content-sha1", "dirty": False}


def compute_budget_cap(full_run_cost_usd: float, sprint_plan: dict) -> float:
    """Hard budget cap for N21-N23 = full_run_cost x (sum of sprint full_runs + regression_runs) x (1 + safety_margin),
    rounded UP to the next cent (beware float noise: round to 6 decimals before the ceiling)."""
    total_runs = sum(v["full_runs"] for v in sprint_plan["sprints"].values()) + sprint_plan["regression_runs"]
    raw = full_run_cost_usd * total_runs * (1.0 + sprint_plan["safety_margin"])
    cents = math.ceil(round(raw * 100.0, 6))
    return cents / 100.0


def build_manifest(team_name: str, baseline: dict, exclusions: list[dict], k: int, n_trials: int,
                   harness: str = "team", simulator: str = "ref", model: str = "team",
                   frozen_at: str | None = None) -> dict:
    """Assemble the manifest following the template in the lab guide (same keys, same order).

    * benchmark.repo_commit_sha  <- PIN.json commit_sha (only if the tree hash still matches PIN.json, else raise)
    * benchmark.task_ids_sha256  <- sha256 of the ORIGINAL slices/retail_dev_task_ids.json (must match SHA256SUMS)
    * benchmark.total_tasks      <- number of ids in that file; also add evaluated_tasks (after exclusions)
    * harness.git_commit_sha     <- harness_commit_sha() (the team's own commit) + sha_source + dirty
    * harness.release_sha / release_tree_match <- agent_harness/PIN.json and verify_harness_pin(HARNESS_DIR)
    * harness.system_prompt_sha256 <- sha256 of the prompt file of the harness used for the baseline
    * models.*                   <- SNAPSHOT ids (never aliases) + params from config/models.yaml
    * protocol.hard_budget_cap_usd_n21_n23 <- compute_budget_cap(baseline full_run_cost_usd, sprint_plan)
    * baseline_metrics           <- rounded: rates 4 d.p., USD 4 d.p., seconds 2 d.p.
    * environment                <- python version, requirements.lock sha256 and the INSTALLED versions
                                    (check_lockfile); refuse to build if the lockfile check fails
    """
    registry = load_yaml(CONFIG / "models.yaml")
    guard = load_yaml(CONFIG / "eval_config.yaml")["guardrails"]
    pin = json.loads((BENCH_DIR / "PIN.json").read_text())
    rel = baseline["reliability"]
    econ = baseline["economics"]
    bpin = verify_pin(BENCH_DIR)
    if not bpin["ok"]:
        raise ValueError("benchmark tree does not match PIN.json")
    sums = verify_checksums(SLICES / "SHA256SUMS")
    if not sums.get("retail_dev_task_ids.json"):
        raise ValueError("retail_dev_task_ids.json checksum mismatch")
    lf = check_lockfile(ROOT / "requirements.lock")
    if not lf["ok"]:
        raise ValueError("lockfile mismatch: " + "; ".join(lf["mismatches"]))

    task_ids_path = SLICES / "retail_dev_task_ids.json"
    raw_ids = json.loads(task_ids_path.read_text(encoding="utf-8"))
    total_tasks = len(raw_ids["task_ids"] if isinstance(raw_ids, dict) else raw_ids)

    hinfo = harness_commit_sha(HARNESS_DIR)
    hpin = verify_harness_pin(HARNESS_DIR)
    prompt_rel = registry["harnesses"][harness]["system_prompt"]
    prompt_sha = sha256_file(ROOT / prompt_rel)

    t_entry = registry["targets"][model]
    s_entry = registry["simulators"][simulator]
    sprint_plan = load_yaml(CONFIG / "sprint_plan.yaml")
    eval_cfg = load_yaml(CONFIG / "eval_config.yaml")

    return {
        "team_name": team_name,
        "frozen_at": frozen_at or datetime.now(ICT).isoformat(timespec="seconds"),
        "benchmark": {
            "name": "tau2-bench-retail",
            "version": (BENCH_DIR / "VERSION").read_text(encoding="utf-8").strip(),
            "repo_commit_sha": pin["commit_sha"],
            "tree_sha256": pin["tree_sha256"],
            "task_ids_file": "slices/retail_dev_task_ids.json",
            "task_ids_sha256": sha256_file(task_ids_path),
            "total_tasks": total_tasks,
            "evaluated_tasks": int(baseline["metadata"]["N"]),
            "audit_exclusions": [
                {"id": e["id"], "reason": e["reason"], "trajectories": e["trajectories"]}
                for e in exclusions
            ],
        },
        "harness": {
            "git_commit_sha": hinfo["sha"],
            "sha_source": hinfo["source"],
            "dirty": hinfo["dirty"],
            "release_sha": hpin["release_sha"],
            "release_tree_match": hpin["ok"],
            "system_prompt_file": prompt_rel,
            "system_prompt_sha256": prompt_sha,
        },
        "models": {
            "target_model": t_entry["snapshot"],
            "target_params": dict(t_entry["params"]),
            "user_simulator": s_entry["snapshot"],
            "simulator_params": dict(s_entry["params"]),
        },
        "protocol": {
            "k": int(k),
            "n_trials": int(n_trials),
            "seed": eval_cfg["seed"],
            "max_turns": int(guard["max_turns"]),
            "max_retries": int(guard["max_retries"]),
            "request_timeout_sec": guard["request_timeout_sec"],
            "hard_budget_cap_usd_n21_n23": compute_budget_cap(econ["full_run_cost_usd"], sprint_plan),
        },
        "baseline_metrics": {
            "pass_1": round(rel["pass_1"], 4),
            "pass_k": round(rel["pass_k"], 4),
            "ci_95_pass_k": [round(float(x), 4) for x in rel["pass_k_bootstrap_ci"]],
            "ci_95_pass_1_wilson": [round(float(x), 4) for x in rel["pass_1_wilson_ci"]],
            "cost_per_solved_task_usd": round(econ["cost_per_solved_task_usd"], 4),
            "latency_per_solved_task_sec": round(econ["latency_per_solved_task_sec"], 2),
            "p50_latency_sec": round(econ["p50_latency_sec"], 2),
            "p95_latency_sec": round(econ["p95_latency_sec"], 2),
            "eval_overhead_usd": round(econ["eval_overhead_usd"], 4),
            "full_run_cost_usd": round(econ["full_run_cost_usd"], 4),
        },
        "environment": {
            "python": lf["python"],
            "requirements_lock_sha256": sha256_file(ROOT / "requirements.lock"),
            "packages": lf["packages"],
        },
    }


def validate_manifest(m: dict) -> list[str]:
    """Gate 4 checks. Return problems (empty == OK):
      * team_name set and not a template placeholder (contains '<' or '>');
      * frozen_at parses as ISO-8601 WITH a timezone offset;
      * benchmark.repo_commit_sha and harness.git_commit_sha are 40 lowercase hex;
        benchmark.task_ids_sha256 and harness.system_prompt_sha256 are 64 lowercase hex;
      * models.target_model / models.user_simulator present and contain neither 'latest' nor 'preview';
      * protocol: 1 <= k <= n_trials (ints) and hard_budget_cap_usd_n21_n23 > 0;
      * baseline_metrics: pass_1, pass_k in [0, 1]; ci_95_pass_k = [lo, hi] with lo <= pass_k <= hi;
        cost/latency/overhead values >= 0;
      * every audit_exclusions entry has id and reason in {Ambiguous-Instruction, Checker-Bug}.
      * harness.dirty is not True: a manifest frozen from uncommitted harness changes is not reproducible.
    """
    problems: list[str] = []

    def _is_num(x) -> bool:
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    def _is_int(x) -> bool:
        return isinstance(x, int) and not isinstance(x, bool)

    tn = m.get("team_name")
    if not isinstance(tn, str) or not tn.strip() or "<" in tn or ">" in tn:
        problems.append("team_name missing or contains template placeholder")

    fa = m.get("frozen_at")
    if not isinstance(fa, str):
        problems.append("frozen_at missing")
    else:
        try:
            dt = datetime.fromisoformat(fa)
            if dt.tzinfo is None:
                problems.append("frozen_at missing timezone offset")
        except ValueError:
            problems.append(f"frozen_at invalid ISO-8601: {fa!r}")

    for sec in ("benchmark", "harness", "models", "protocol", "baseline_metrics"):
        if not isinstance(m.get(sec), dict):
            problems.append(f"missing '{sec}' section")

    b = m.get("benchmark") if isinstance(m.get("benchmark"), dict) else {}
    if not SHA1_RE.match(str(b.get("repo_commit_sha", ""))):
        problems.append("benchmark.repo_commit_sha must be 40 lowercase hex")
    if not SHA256_RE.match(str(b.get("task_ids_sha256", ""))):
        problems.append("benchmark.task_ids_sha256 must be 64 lowercase hex")

    excl = b.get("audit_exclusions") if "audit_exclusions" in b else m.get("audit_exclusions", [])
    if not isinstance(excl, list):
        problems.append("audit_exclusions must be a list")
    else:
        for i, entry in enumerate(excl):
            if not isinstance(entry, dict) or not entry.get("id") or entry.get("reason") not in {"Ambiguous-Instruction", "Checker-Bug"}:
                problems.append(f"audit_exclusions[{i}] invalid entry: {entry!r}")

    h = m.get("harness") if isinstance(m.get("harness"), dict) else {}
    if not SHA1_RE.match(str(h.get("git_commit_sha", ""))):
        problems.append("harness.git_commit_sha must be 40 lowercase hex")
    if not SHA256_RE.match(str(h.get("system_prompt_sha256", ""))):
        problems.append("harness.system_prompt_sha256 must be 64 lowercase hex")
    if h.get("dirty") is True:
        problems.append("harness.dirty is True (uncommitted harness changes)")

    mods = m.get("models") if isinstance(m.get("models"), dict) else {}
    for mk in ("target_model", "user_simulator"):
        val = mods.get(mk)
        if not isinstance(val, str) or not val.strip():
            problems.append(f"models.{mk} missing")
        elif "latest" in val.lower() or "preview" in val.lower():
            problems.append(f"models.{mk} must be a pinned snapshot (not {val!r})")

    prot = m.get("protocol") if isinstance(m.get("protocol"), dict) else {}
    k_val, n_val = prot.get("k"), prot.get("n_trials")
    if not (_is_int(k_val) and _is_int(n_val) and 1 <= k_val <= n_val):
        problems.append(f"protocol k/n_trials invalid: k={k_val!r}, n_trials={n_val!r}")
    cap = prot.get("hard_budget_cap_usd_n21_n23")
    if not (_is_num(cap) and cap > 0):
        problems.append(f"protocol.hard_budget_cap_usd_n21_n23 must be > 0, got {cap!r}")

    bm = m.get("baseline_metrics") if isinstance(m.get("baseline_metrics"), dict) else {}
    p1, pk = bm.get("pass_1"), bm.get("pass_k")
    if not (_is_num(p1) and 0.0 <= p1 <= 1.0):
        problems.append(f"baseline_metrics.pass_1 out of [0, 1]: {p1!r}")
    if not (_is_num(pk) and 0.0 <= pk <= 1.0):
        problems.append(f"baseline_metrics.pass_k out of [0, 1]: {pk!r}")
    ci = bm.get("ci_95_pass_k")
    if (not isinstance(ci, list) or len(ci) != 2 or not all(_is_num(x) for x in ci)
            or not _is_num(pk) or not (ci[0] <= pk <= ci[1])):
        problems.append(f"baseline_metrics.ci_95_pass_k invalid for pass_k={pk!r}: {ci!r}")
    for nk in ("cost_per_solved_task_usd", "latency_per_solved_task_sec", "p95_latency_sec", "eval_overhead_usd"):
        v = bm.get(nk)
        if not (_is_num(v) and v >= 0):
            problems.append(f"baseline_metrics.{nk} must be >= 0, got {v!r}")

    return problems


def write_manifest(m: dict, path: Path) -> None:
    problems = validate_manifest(m)
    if problems:
        raise ValueError("manifest invalid:\n - " + "\n - ".join(problems))
    path.write_text("# Frozen baseline contract — Milestone C-M1. Do NOT edit by hand after the freeze.\n"
                    + yaml.safe_dump(m, sort_keys=False, allow_unicode=True), encoding="utf-8")
