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

# Build the optimized program to out/transfuse and the conformance runner to out/conform
[parallel]
build: build-transfuse build-conform

[private]
build-transfuse:
    mkdir -p out
    blood build transfuse.main --release -o out/transfuse

[private]
build-conform:
    mkdir -p out
    blood build transfuse.conform.main --release -o out/conform

# Compare out/transfuse with FFmpeg on every conformance stream, or those matching a filter,
# e.g. `just conform cabac`, `just conform "hevc main 10"`. Run `just build` first.
[positional-arguments]
@conform *args:
    out/conform --corpus "{{shared}}/corpus" --reference "{{shared}}/out/ref" "$@"

# Download the official H.264 and HEVC conformance streams into corpus/
corpus:
    mkdir -p corpus
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/h264-conformance corpus/
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/hevc-conformance corpus/

# Run before publishing
ready: check lint test
