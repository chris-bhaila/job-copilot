"""
Eval harness for the Job-Application Copilot.

Run from backend/ with the venv active:
    python eval/run_eval.py --no-llm          # retrieval hit rate only: free, instant
    python eval/run_eval.py                   # retrieval + LLM matching, vector vs hybrid
    python eval/run_eval.py --modes hybrid --runs 3
"""
import os
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from rag import matcher as matcher_mod
from rag.jd_parser import Requirement
from rag.matcher import MatchResult, _compute_fit_score
from rag.vectorstore import retrieve

EVAL_DIR = Path(__file__).resolve().parent
DATASET = EVAL_DIR / os.environ.get("EVAL_DATA", "test_jds.jsonl")
RESULTS = EVAL_DIR / "results"
TOP_K = 3
LEVELS = {"strong", "partial", "none"}
CATEGORIES = {"must_have", "nice_to_have"}


def load_dataset():
    jds = []
    for n, line in enumerate(DATASET.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            jd = json.loads(line)
        except json.JSONDecodeError as e:
            sys.exit(f"{DATASET.name} line {n}: invalid JSON ({e}). Each record must be on ONE line.")
        for r in jd["requirements"]:
            if r["expected_level"] not in LEVELS or r["category"] not in CATEGORIES:
                sys.exit(f"{jd['id']}: bad level/category in {r['text']!r}")
            if r["expected_level"] != "none" and not r["evidence_ids"]:
                print(f"warning: {jd['id']}: {r['text']!r} is labeled {r['expected_level']} but has no evidence_ids")
        jds.append(jd)
    if not jds:
        sys.exit(f"{DATASET} is empty")
    return jds


def retrieval_hit_rate(jds, mode):
    """Of requirements that have real evidence, how often is a correct chunk in the top-k?"""
    hits, total, misses = 0, 0, []
    for jd in jds:
        for r in jd["requirements"]:
            if not r["evidence_ids"]:
                continue
            total += 1
            got = [c["id"] for c in retrieve(r["text"], top_k=TOP_K, mode=mode)]
            if set(got) & set(r["evidence_ids"]):
                hits += 1
            else:
                misses.append({"jd": jd["id"], "requirement": r["text"], "got": got, "wanted": r["evidence_ids"]})
    return {"hits": hits, "total": total, "rate": hits / total if total else 0.0, "misses": misses}


def run_matching(jds, mode, runs):
    """Run the real matcher on every frozen requirement using the given retrieval mode."""
    assert hasattr(matcher_mod, "retrieve"), "matcher no longer imports retrieve; patch needs updating"
    matcher_mod.retrieve = lambda q, top_k=3: retrieve(q, top_k=top_k, mode=mode)

    samples = []
    for run in range(runs):
        for jd in jds:
            for r in jd["requirements"]:
                req = Requirement(text=r["text"], category=r["category"], skill_area="eval")
                result = None
                for attempt in range(2):
                    try:
                        result = matcher_mod._match_single_requirement(req)
                        break
                    except Exception as e:
                        err = f"{type(e).__name__}: {str(e)[:120]}"
                        time.sleep(2)
                samples.append({"jd": jd["id"], "run": run, "text": r["text"], "category": r["category"],
                                "expected": r["expected_level"], "result": result,
                                "error": None if result else err})
    return samples


def metrics(samples):
    ok = [s for s in samples if s["result"]]
    none_exp = [s for s in ok if s["expected"] == "none"]
    claim_exp = [s for s in ok if s["expected"] != "none"]
    confusion = Counter((s["expected"], s["result"].match_level) for s in ok)

    fit = {}
    for jd_id, run in {(s["jd"], s["run"]) for s in ok}:
        group = [s for s in ok if s["jd"] == jd_id and s["run"] == run]
        pred = _compute_fit_score([s["result"] for s in group])
        exp = _compute_fit_score([MatchResult(requirement=s["text"], category=s["category"],
                                              match_level=s["expected"], reasoning="expected") for s in group])
        fit.setdefault(jd_id, []).append((exp, pred))

    return {
        "n": len(ok),
        "errors": len(samples) - len(ok),
        "accuracy": sum(s["expected"] == s["result"].match_level for s in ok) / len(ok) if ok else 0.0,
        # claimed partial/strong where the true answer is none: the serious error
        "false_claim_rate": sum(s["result"].match_level != "none" for s in none_exp) / len(none_exp) if none_exp else 0.0,
        # said none where real evidence exists
        "missed_rate": sum(s["result"].match_level == "none" for s in claim_exp) / len(claim_exp) if claim_exp else 0.0,
        "confusion": {f"{e}->{p}": c for (e, p), c in sorted(confusion.items())},
        "fit": {k: {"expected": v[0][0], "predicted": [p for _, p in v]} for k, v in fit.items()},
    }


def write_bullet_review(samples, mode, stamp):
    """Bullets must be checked by a human against the evidence the model saw."""
    path = RESULTS / f"bullets_review_{mode}_{stamp}.md"
    lines = [f"# Bullet review ({mode})", "", "Mark any bullet that claims more than the evidence says.", ""]
    for s in samples:
        if s["run"] != 0:
            continue
        res = s["result"]
        if not res or not res.drafted_bullet:
            continue
        lines += [f"## [{s['jd']}] {s['text']}", f"- expected: {s['expected']}, predicted: {res.match_level}",
                  f"- BULLET: {res.drafted_bullet}", "- evidence the model saw:"]
        for c in retrieve(s["text"], top_k=TOP_K, mode=mode):
            lines.append(f"  - [{c['id']}] " + c["text"].replace("\n", " | ")[:300])
        lines += ["- supported? [ ] yes  [ ] no", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", default="vector,hybrid")
    ap.add_argument("--runs", type=int, default=1, help="repeat LLM matching N times (it is not deterministic)")
    ap.add_argument("--no-llm", action="store_true", help="retrieval metrics only")
    args = ap.parse_args()

    jds = load_dataset()
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    n_req = sum(len(j["requirements"]) for j in jds)
    print(f"{len(jds)} JD(s), {n_req} requirements\n")

    report = {}
    for mode in args.modes.split(","):
        entry = {"retrieval": retrieval_hit_rate(jds, mode)}
        if not args.no_llm:
            samples = run_matching(jds, mode, args.runs)
            entry["matching"] = metrics(samples)
            entry["bullet_review"] = str(write_bullet_review(samples, mode, stamp))
            entry["samples"] = [{k: v for k, v in s.items() if k != "result"} |
                                {"predicted": s["result"].match_level if s["result"] else None,
                                 "bullet": s["result"].drafted_bullet if s["result"] else None}
                                for s in samples]
        report[mode] = entry

    print(f"{'mode':<8}{'hit@'+str(TOP_K):<14}{'accuracy':<11}{'false-claim':<13}{'missed':<9}errors")
    for mode, e in report.items():
        r = e["retrieval"]
        hit = f"{r['hits']}/{r['total']}"
        if "matching" in e:
            m = e["matching"]
            print(f"{mode:<8}{hit:<14}{m['accuracy']:<11.0%}{m['false_claim_rate']:<13.0%}{m['missed_rate']:<9.0%}{m['errors']}")
        else:
            print(f"{mode:<8}{hit}")
    for mode, e in report.items():
        for miss in e["retrieval"]["misses"]:
            print(f"\n[{mode} retrieval miss] {miss['requirement']}\n  got {miss['got']}, wanted one of {miss['wanted']}")
        if "matching" in e:
            print(f"\n[{mode}] confusion (expected->predicted): {e['matching']['confusion']}")
            for jd_id, f in e["matching"]["fit"].items():
                print(f"[{mode}] {jd_id} fit expected {f['expected']} vs predicted {f['predicted']}")

    out = RESULTS / f"run_{stamp}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main()