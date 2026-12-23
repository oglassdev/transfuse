#!/usr/bin/env python3
"""Compares the instructions out/transfuse executes with the numbers saved in tools/perf.json.

Counts repeat within a few millionths whatever else the machine does, so any difference comes from
the code. For cases that moved, lists the functions responsible. "new" ones used less than 0.2%
before or didn't exist: often helpers that are no longer inlined.
"""
import argparse
import collections
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SAVED = Path(__file__).with_name("perf.json")
PERIOD = 1_000_003
RUNS = 3

CASES = {
    "h264 decode cavlc": ["decode", "h264-conformance/BA1_FT_C.264"],
    "h264 decode mbaff": ["decode", "h264-conformance/CAMA1_TOSHIBA_B.264"],
    "h264 decode 8x8": ["decode", "h264-conformance/FRext/Freh12_B.264"],
    "hevc decode": ["decode", "hevc-conformance/RAP_A_docomo_4.bit"],
    "hevc decode 10-bit": ["decode", "hevc-conformance/WPP_A_ericsson_MAIN10_2.bit"],
    "h264 encode effort 0": ["encode", "h264-conformance/BA_MW_D.264", "--effort", "0"],
    "h264 encode effort 3": ["encode", "h264-conformance/BA_MW_D.264", "--effort", "3"],
    "hevc encode effort 0": ["encode", "h264-conformance/BA_MW_D.264", "-c", "hevc", "--effort", "0"],
    "hevc encode effort 3": ["encode", "h264-conformance/BA_MW_D.264", "-c", "hevc", "--effort", "3"],
}


def command(program, corpus, case):
    verb, stream, *options = CASES[case]
    output = ["-f", "null"] if verb == "decode" else ["-o", "/dev/null", "--crf", "27"]
    return [program, verb, str(corpus / stream), "-t", "1", *output, *options]


def run(argv):
    result = subprocess.run(argv, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"exit status {result.returncode} from: {' '.join(argv)}\n{result.stderr}")
    return result


def count(argv):
    lines = run(["perf", "stat", "-x,", "-e", "instructions:u", *argv]).stderr.splitlines()
    return next(int(line.split(",")[0]) for line in lines if "instructions" in line)


def by_function(argv, total):
    """Function -> its share of `total`, for those with at least 0.2%."""
    samples = collections.Counter()
    with tempfile.TemporaryDirectory() as directory:
        data = f"{directory}/perf.data"
        for _ in range(RUNS):
            run(["perf", "record", "-q", "-e", "instructions:u", "-c", str(PERIOD), "-o", data, *argv])
            report = run(["perf", "report", "-i", data, "--no-children", "-F", "sample,symbol", "--stdio"]).stdout
            for number, symbol in re.findall(r"^\s*(\d+)\s+\[\.\]\s+(\S.*?)\s*$", report, re.MULTILINE):
                samples[re.sub(r"^blood\$(transfuse_transfuse\.)?|\$[0-9a-f]{32}$", "", symbol)] += int(number)
    scale = total / samples.total()
    return {name: round(n * scale) for name, n in samples.most_common() if n >= samples.total() / 500}


def explain(before, now, total):
    changes = {name: now.get(name, 0) - before.get(name, 0) for name in before | now}
    for name, change in sorted(changes.items(), key=lambda item: -abs(item[1]))[:12]:
        if abs(change) >= total / 200:
            mark = "new " if name not in before else "gone" if name not in now else "    "
            print(f"    {change / 1e6:+9.1f}M  {mark} {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--program", default="out/transfuse")
    parser.add_argument("--save", action="store_true", help="save these numbers as the ones to compare with")
    parser.add_argument("--tolerance", type=float, default=0.3, help="percent to ignore (default: 0.3)")
    args = parser.parse_args()

    saved = {} if args.save else json.loads(SAVED.read_text())
    slower = False
    for case in CASES:
        argv = command(args.program, args.corpus, case)
        total = count(argv)
        if args.save:
            saved[case] = {"instructions": total, "functions": by_function(argv, total)}
            print(f"{case:22} {total / 1e6:9.1f}M")
            continue
        before = saved[case]
        change = 100 * (total / before["instructions"] - 1)
        print(f"{case:22} {before['instructions'] / 1e6:9.1f}M -> {total / 1e6:9.1f}M  {change:+6.2f}%")
        if abs(change) > args.tolerance:
            slower |= change > 0
            explain(before["functions"], by_function(argv, total), total)
    if args.save:
        rows = ",\n".join(f"{json.dumps(case)}: {json.dumps(numbers)}" for case, numbers in saved.items())
        SAVED.write_text(f"{{\n{rows}\n}}\n")
    sys.exit(slower)


if __name__ == "__main__":
    main()
