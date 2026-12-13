"""Write <dataset>/excluded_pairs.json for a production folder (same rule as _main_v1 / _main_v2):
  - a pair whose Python check failed (pairs/pair_XXXX/pair_check.json "passed": false) is excluded
  - plus pairs listed by hand in <dataset>/_source_snapshot/manual_exclusions.json
Raw data is kept (nothing deleted). wm_dataset.make_splits reads the file and leaves these pairs out.

  py -3.11 Learning/make_exclusions.py Episodes/_reallab_v1
"""
import json
import sys
import time
from pathlib import Path


def main():
    root = Path(sys.argv[1])
    out = {"note": f"Pairs excluded from training/evaluation, made by Learning/make_exclusions.py on {time.strftime('%Y-%m-%d %H:%M')}. "
                   "Rule: Python pair check failed, or listed in _source_snapshot/manual_exclusions.json. Raw data is kept.",
           "excluded": []}
    seen = set()
    for f in sorted(root.glob("pairs/pair_*/pair_check.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("passed", False):
            failed = [c.get("check", "?") for c in d.get("checks", []) if isinstance(c, dict) and not c.get("pass", True)]
            out["excluded"].append({"pair": d["pair_id"], "scenes": [d.get("A"), d.get("B")],
                                    "reason": "Python pair check failed: " + ", ".join(failed[:5])})
            seen.add(d["pair_id"])
    man = root / "_source_snapshot" / "manual_exclusions.json"
    if man.is_file():
        for e in json.loads(man.read_text(encoding="utf-8")):
            if e["pair"] not in seen:
                out["excluded"].append(e)
                seen.add(e["pair"])
    (root / "excluded_pairs.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(out['excluded'])} pairs excluded: {sorted(seen)}")


if __name__ == "__main__":
    main()
