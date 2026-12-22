export PATH := env("HOME") / ".blood/bin:" + env("PATH")

# Dev builds fail to link with GNU ld on Blood 0.0.19 unless the CPU is generic. This turns off
# newer CPU instructions, so `build` leaves it unset.
# Remove once https://github.com/anomalyco/blood/issues/59 is fixed.
dev_cpu := "BLOOD_CPU=generic"

# Worktrees share the main checkout's streams and FFmpeg hashes.
shared := `dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`

default:
    @just --list

check:
    blood check

lint:
    blood lint

# Run the tests, or only some, e.g. `just test -k cabac`
test *args:
    {{dev_cpu}} blood test {{args}}

# Build the optimized program to out/transfuse, and out/conform, out/bench-encode and out/fuzz
[parallel]
build: build-transfuse build-conform build-bench-encode build-fuzz

[private]
build-transfuse:
    mkdir -p out
    blood build transfuse.main --release -o out/transfuse

[private]
build-conform:
    mkdir -p out
    blood build transfuse.conform.main --release -o out/conform

[private]
build-bench-encode:
    mkdir -p out
    blood build transfuse.enc_bench.main --release -o out/bench-encode

[private]
build-fuzz:
    mkdir -p out
    blood build transfuse.fuzz.main --release -o out/fuzz

# Compare out/transfuse with FFmpeg on every conformance stream, or those matching a filter,
# e.g. `just conform cabac`, `just conform "hevc main 10"`. Run `just build` first.
[positional-arguments]
@conform *args:
    out/conform --corpus "{{shared}}/corpus" --reference "{{shared}}/out/ref" --official "{{shared}}/refs/conformance" "$@"

# Compare our H.264 encoder with libx264: BD-rate, speed, and whether our decoder and FFmpeg agree
# on its streams, e.g. `just bench-encode --quick`, `just bench-encode screen`. `just build` first.
[positional-arguments]
@bench-encode *args:
    out/bench-encode --corpus "{{shared}}/corpus" --cache "{{shared}}/out" "$@"

# Compare decoding speed and memory with FFmpeg on generated 1080p clips at 1, 4 and 16 threads,
# or e.g. `just bench --threads 8 FILE`. Run `just build` first.
[positional-arguments]
@bench *args:
    python3 tools/bench.py --shared "{{shared}}" "$@"

# Decode damaged streams for about a minute, looking for traps, hangs and runaway memory, e.g.
# `just fuzz`, `just fuzz hevc --seed 7 --seconds 600`. Run `just build` first.
[positional-arguments]
@fuzz *args:
    out/fuzz --corpus "{{shared}}/corpus" "$@"

# Download the official H.264 and HEVC conformance streams into corpus/
corpus:
    mkdir -p corpus
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/h264-conformance corpus/
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/hevc-conformance corpus/

# Run before publishing
ready: check lint test
