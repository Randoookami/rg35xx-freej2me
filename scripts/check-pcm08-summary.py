#!/usr/bin/env python3
"""Validate accounting identities, not device quality, for one PCM08 summary."""
import argparse
from pathlib import Path

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("log", type=Path)
    ap.add_argument("--unit", action="store_true")
    args = ap.parse_args()
    rows = [l for l in args.log.read_text(errors="replace").splitlines() if l.startswith("PCM08_SUMMARY ")]
    if len(rows) != 1:
        raise SystemExit(f"Expected one PCM08 summary, got {len(rows)}")
    d = {k: int(v) for k,v in (part.split("=") for part in rows[0].split()[1:])}
    def check(ok, msg):
        if not ok:
            raise SystemExit("PCM08 accounting: " + msg)
    check(d["schema"] == 1 and d["calls"] > 0, "schema/calls")
    check(d["calls"] == d["startup"] + d["active"] + d["closed"], "phases")
    check(d["active"] == d["active_fresh"] + d["active_missed"], "active accounting")
    check(d["ticks"] == d["delivered"] + d["silent"], "transport accounting")
    check(d["requested"] >= d["delivered"] + d["dropped"], "request accounting")
    check(d["calls"] == d["batch_calls"] + d["batch_absent"], "callbacks")
    check(d["offered_frames"] == d["batch_calls"] * 735, "offered")
    check(0 <= d["accepted_frames"] <= d["offered_frames"], "accepted")
    check(d["gap_gt100ms"] <= d["gap_gt50ms"] <= d["gap_gt25ms"] <= d["gaps"], "gap buckets")
    check(d["max_miss_streak"] <= d["active_missed"], "streak")
    check(d["invalid_batches"] == 0 and d["clock_errors"] == 0, "invalid measurements")
    if args.unit:
        check(d["calls"] == 4 and d["delivered"] == 1 and d["dropped"] == 1
              and d["short_batches"] == 4 and d["accepted_frames"] == 2936, "injected faults")
    else:
        check(d["active_fresh"] > 0 and d["errors"] == 0, "working transport")
        check(d["batch_absent"] == 0 and d["short_batches"] == 0, "host callback")
    print(rows[0])
    print("PCM08_SUMMARY_GATE=PASS")

if __name__ == "__main__":
    main()
