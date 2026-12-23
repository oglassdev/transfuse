#!/usr/bin/env python3
"""Compares the decoding speed of out/transfuse and ffmpeg on the same clips and thread counts.

Neither side writes its output. Runs are interleaved and the fastest of each counts, which keeps
other load on the machine from favouring one side. Clips are made once, in out/bench/.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

NOISE = "noise=alls=12:allf=t"
X264 = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "4", "-bf", "3", "-g", "250"]


def clips(corpus):
    """Name -> ffmpeg arguments: detail, bitrate and entropy coder differ."""
    size = "size=1920x1080:rate=30"
    natural = corpus / "h264-conformance/src19td.IBP.264"
    return {
        # Camera footage scaled up, at a usual bitrate.
        "natural-cabac": ["-i", str(natural), "-vf", "scale=1920:1080:flags=lanczos", *X264, "-crf", "23"],
        # Mostly flat and static: skipped macroblocks dominate.
        "flat-cabac": ["-f", "lavfi", "-i", f"testsrc2={size}", *X264, "-crf", "25"],
        # Noise at a high bitrate: residuals and CABAC dominate.
        "noise-cabac": ["-f", "lavfi", "-i", f"testsrc2={size}", "-vf", NOISE, *X264, "-b:v", "40M"],
        "zoom-cavlc": ["-f", "lavfi", "-i", f"mandelbrot={size}", "-vf", NOISE, *X264, "-b:v", "20M", "-coder", "vlc"],
    }


def make_clips(directory, corpus, frames):
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, args in clips(corpus).items():
        path = directory / f"{name}-{frames}.264"
        if not path.exists():
            print(f"making {path}", file=sys.stderr)
            part = path.with_suffix(".part")
            subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-frames:v", str(frames), "-f", "h264", str(part)], check=True)
            part.rename(path)
        paths.append(path)
    return paths


def run(argv, env=None):
    """Seconds and peak resident MiB of a command."""
    start = time.perf_counter()
    child = subprocess.Popen(argv, stdout=subprocess.DEVNULL, env={**os.environ, **(env or {})})
    _, status, usage = os.wait4(child.pid, 0)
    seconds = time.perf_counter() - start
    child.returncode = os.waitstatus_to_exitcode(status)
    if child.returncode != 0:
        sys.exit(f"exit status {child.returncode} from: {' '.join(argv)}")
    return seconds, usage.ru_maxrss / 1024


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clips", nargs="*", type=Path, help="streams to use instead of the generated clips")
    parser.add_argument("--shared", type=Path, default=Path("."), help="checkout with corpus/ and out/bench/")
    parser.add_argument("--transfuse", type=Path, default=Path("out/transfuse"), help="decoder to test")
    parser.add_argument("--threads", type=lambda s: [int(n) for n in s.split(",")], default=[1, 4, 16], help="thread counts, separated by commas")
    parser.add_argument("--runs", type=int, default=3, help="runs of each program, of which the fastest counts")
    parser.add_argument("--frames", type=int, default=100, help="length of the generated clips")
    options = parser.parse_args()

    paths = options.clips or make_clips(options.shared / "out/bench", options.shared / "corpus", options.frames)
    print(f"load average {' '.join(f'{n:.1f}' for n in os.getloadavg())} on {os.cpu_count()} CPUs, best of {options.runs}")
    print(f"{'':<26}{'frames/s':^30}   {'transfuse against':^20}  {'peak MiB':^16}")
    print(f"{'clip':<18}{'threads':>7} {'transfuse':>10}{'ffmpeg':>9}{'ff no asm':>10}   {'ffmpeg':>9}{'no asm':>9}   {'transfuse':>9}{'ffmpeg':>7}")
    ratios = {}
    for path in paths:
        probe = ["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)]
        frames = int(subprocess.run(probe, check=True, capture_output=True, text=True).stdout.split()[0].strip(","))
        for n in options.threads:
            ffmpeg = ["-v", "error", "-threads", str(n), "-i", str(path), "-f", "null", "-"]
            ours = [str(options.transfuse), "decode", str(path), "-f", "null"]
            # The variable sizes transfuse's pool directly; `-t` would start a second process.
            commands = [(ours, {"BLOOD_THREADS": str(n)}), (["ffmpeg", *ffmpeg], None), (["ffmpeg", "-cpuflags", "0", *ffmpeg], None)]
            best, peak = [float("inf")] * 3, [0.0] * 3
            for _ in range(options.runs):
                for i, (argv, env) in enumerate(commands):
                    seconds, mib = run(argv, env)
                    best[i], peak[i] = min(best[i], seconds), max(peak[i], mib)
            speed = [frames / s for s in best]
            ratios.setdefault(n, []).append((speed[0] / speed[1], speed[0] / speed[2]))
            print(f"{path.stem:<18}{n:>7} {speed[0]:>10.0f}{speed[1]:>9.0f}{speed[2]:>10.0f}   {speed[0] / speed[1]:>8.2f}x{speed[0] / speed[2]:>8.2f}x   {peak[0]:>9.0f}{peak[1]:>7.0f}", flush=True)
    for n, pairs in ratios.items():
        mean = [1.0, 1.0]
        for pair in pairs:
            mean = [m * r ** (1 / len(pairs)) for m, r in zip(mean, pair)]
        print(f"{'geometric mean':<18}{n:>7} {'':>29}   {mean[0]:>8.2f}x{mean[1]:>8.2f}x")
    print(f"load average after {' '.join(f'{n:.1f}' for n in os.getloadavg())}")


main()
