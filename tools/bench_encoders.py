#!/usr/bin/env python3
"""Compares transfuse's encoders with libx264 and libx265 on YUV4MPEG2 clips.

Every clip is encoded at several qualities. Sizes and times are then compared at equal quality, as
averages over the qualities that both encoders reach (the Bjontegaard method). All encoders take
turns on the same input, so other load on the machine favours none of them. Results are kept in a
file, and a second run only does what is missing.
"""
import argparse
import itertools
import json
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

ENCODERS = {
    "h264": ["transfuse 0", "transfuse 3", "x264 medium", "x264 slow"],
    "hevc": ["transfuse 0", "transfuse 3", "x265 medium", "x265 slow"],
}


def command(options, codec, encoder, clip, crf, threads, out):
    program, setting = encoder.split()
    if program == "transfuse":
        return [str(options.transfuse.resolve()), "encode", str(clip), "-c", codec, "-e", setting, "--crf", str(crf),
                "--tune", options.tune, "-t", str(threads), "-o", out]
    argv = [options.ffmpeg, "-v", "error", "-nostdin", "-y", "-i", str(clip), "-c:v", f"lib{program}",
            "-preset", setting, "-tune", options.tune, "-crf", str(crf), "-threads", str(threads)]
    if program == "x265":
        pools = "none:frame-threads=1" if threads == 1 else threads
        argv += ["-x265-params", f"pools={pools}:log-level=error"]
    return argv + ["-f", codec, out]


def quality(options, codec, clip, out):
    """Luma PSNR in dB, or luma SSIM in dB."""
    graph = f"[0:v]settb=1/25,setpts=N[a];[1:v]settb=1/25,setpts=N[b];[a][b]{options.tune}"
    argv = [options.ffmpeg, "-hide_banner", "-nostdin", "-f", codec, "-i", out, "-i", str(clip), "-lavfi", graph, "-f", "null", "-"]
    log = subprocess.run(argv, check=True, capture_output=True, text=True).stderr
    if options.tune == "psnr":
        return float(re.search(r"PSNR y:(\S+)", log)[1])
    return -10 * math.log10(1 - float(re.search(r"SSIM Y:(\S+)", log)[1]))


def measure(options, codec, encoder, clip, crf, threads):
    with tempfile.TemporaryDirectory(dir=options.scratch) as directory:
        out = os.path.join(directory, "out")
        argv = command(options, codec, encoder, clip, crf, threads, out)
        load, start = os.getloadavg()[0], time.perf_counter()
        subprocess.run(argv, check=True, stdout=subprocess.DEVNULL)
        seconds = time.perf_counter() - start
        return {"seconds": seconds, "bytes": os.path.getsize(out), "quality": quality(options, codec, clip, out), "load": load}


def average_ratio(ours, theirs, key):
    """The mean ratio of `key` at equal quality, with the logarithm interpolated between measurements."""
    curves = [sorted((r["quality"], math.log(r[key])) for r in side) for side in (ours, theirs)]
    low, high = max(c[0][0] for c in curves), min(c[-1][0] for c in curves)

    def at(curve, x):
        for (x0, y0), (x1, y1) in itertools.pairwise(curve):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return curve[-1][1]

    points = [low + (high - low) * (i + 0.5) / 200 for i in range(200)]
    return math.exp(sum(at(curves[0], x) - at(curves[1], x) for x in points) / len(points))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("clips", nargs="+", type=Path)
    parser.add_argument("--transfuse", type=Path, default=Path("out/transfuse"))
    parser.add_argument("--ffmpeg", default="ffmpeg", help="an FFmpeg with libx264 and libx265")
    parser.add_argument("--codec", choices=ENCODERS, action="append", help="default: both")
    parser.add_argument("--threads", type=int, default=os.cpu_count())
    parser.add_argument("--crf", type=int, nargs="+", default=[22, 27, 32, 37])
    parser.add_argument("--tune", choices=["psnr", "ssim"], default="psnr", help="what to optimise for and measure")
    parser.add_argument("--results", type=Path, default=Path("out/bench-encoders.json"))
    parser.add_argument("--scratch", help="where encoded streams go for a moment")
    options = parser.parse_args()

    results = json.loads(options.results.read_text()) if options.results.exists() else {}
    for codec in options.codec or ENCODERS:
        def key(encoder, clip, crf):
            return f"{codec} {encoder} {clip.stem} {crf} {options.threads} {options.tune}"

        encoders = ENCODERS[codec]
        for clip in options.clips:
            with open(clip, "rb") as f:  # Into the page cache, so that the first encoder doesn't wait for the disk.
                while f.read(1 << 24):
                    pass
            for crf, encoder in itertools.product(options.crf, encoders):
                if key(encoder, clip, crf) not in results:
                    results[key(encoder, clip, crf)] = measure(options, codec, encoder, clip, crf, options.threads)
                    options.results.write_text(json.dumps(results, indent=1))

        print(f"\n{codec}, {options.threads} threads, at equal {options.tune.upper()}: size and speed", flush=True)
        for ours, theirs in itertools.product(encoders[:2], encoders[2:]):
            ratios = []
            for clip in options.clips:
                sides = [[results[key(e, clip, crf)] for crf in options.crf] for e in (ours, theirs)]
                ratios.append((average_ratio(*sides, "bytes"), 1 / average_ratio(*sides, "seconds")))
            size, speed = (math.prod(r[i] for r in ratios) ** (1 / len(ratios)) for i in (0, 1))
            each = " ".join(f"{c.stem.split('_')[0]} {(s - 1) * 100:+.1f}%/{v:.2f}x" for c, (s, v) in zip(options.clips, ratios))
            print(f"{ours} against {theirs}: {(size - 1) * 100:+.1f}% {speed:.2f}x | {each}", flush=True)


main()
