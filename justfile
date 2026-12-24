export PATH := env("HOME") / ".blood/bin:" + env("PATH")

# Worktrees share the main checkout's streams and FFmpeg hashes.
shared := `dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`

default:
    @just --list

check:
    blood check

lint:
    blood lint

# Run the tests, or only some, e.g. `just test -k cabac`. The encoder tests can take longer than
# Blood's limit of 30 seconds on a busy machine.
test *args:
    BLOOD_TEST_TIMEOUT_MS=180000 blood test {{args}}

# Build the optimized program to out/transfuse, and the tools beside it, whose own speed doesn't
# matter. One at a time: Blood cancels a build of changed source when another one starts, so don't
# make this parallel.
build:
    mkdir -p out
    tools/build-whole transfuse.main out/transfuse
    blood build transfuse.conform.main --release -o out/conform
    blood build transfuse.enc_bench.main --release -o out/bench-encode
    blood build transfuse.fuzz.main --release -o out/fuzz

# Compare out/transfuse with FFmpeg on every conformance stream, or those matching a filter,
# e.g. `just conform cabac`, `just conform "hevc main 10"`. Run `just build` first.
[positional-arguments]
@conform *args:
    out/conform --corpus "{{shared}}/corpus" --reference "{{shared}}/out/ref" --official "{{shared}}/refs/conformance" "$@"

# Compare our encoders with libx264: BD-rate, speed, and whether our decoder and FFmpeg agree
# on its streams, e.g. `just bench-encode --quick`, `just bench-encode screen`. `just build` first.
[positional-arguments]
@bench-encode *args:
    out/bench-encode --corpus "{{shared}}/corpus" --cache "{{shared}}/out" "$@"

# Compare decoding speed and memory with FFmpeg on generated 1080p clips at 1, 4 and 16 threads,
# or e.g. `just bench --threads 8 FILE`. Run `just build` first.
[positional-arguments]
@bench *args:
    python3 tools/bench.py --shared "{{shared}}" "$@"

# Compare the instructions out/transfuse executes with the saved numbers, and name the functions
# that changed. `just perf-check --save` saves new ones, for a commit that changes them on purpose.
# Needs Linux perf. Run `just build` first.
[positional-arguments]
@perf-check *args:
    python3 tools/perf_check.py --corpus "{{shared}}/corpus" "$@"

# Decode damaged streams and encode generated pictures for about a minute, looking for traps, hangs,
# runaway memory and streams that decode to something else than the encoder kept, e.g. `just fuzz`,
# `just fuzz encode/hevc`, `just fuzz hevc --seed 7 --seconds 600`. Run `just build` first.
[positional-arguments]
@fuzz *args:
    out/fuzz --corpus "{{shared}}/corpus" --official "{{shared}}/refs/conformance" "$@"

# Download the official H.264 and HEVC conformance streams into corpus/
corpus:
    mkdir -p corpus
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/h264-conformance corpus/
    rsync -rt --info=stats1 rsync://fate-suite.ffmpeg.org/fate-suite/hevc-conformance corpus/

# Download the start of the uncompressed clips that bench-encode uses into corpus/xiph/
clips:
    #!/usr/bin/env bash
    tools/xiph-clips "{{shared}}/corpus/xiph" <<'END'
    foreman_cif 352 288 60
    bus_cif 352 288 60
    news_cif 352 288 60
    crew_4cif 704 576 60
    harbour_4cif 704 576 60
    park_joy_420_720p50 1280 720 40
    vidyo1_720p_60fps 1280 720 40
    END

# Download the 10-second clips behind the README's numbers into corpus/bench/ (8 GB)
bench-clips:
    #!/usr/bin/env bash
    tools/xiph-clips "{{shared}}/corpus/bench" <<'END'
    blue_sky_1080p25 1920 1080 250
    pedestrian_area_1080p25 1920 1080 250
    riverbed_1080p25 1920 1080 250
    rush_hour_1080p25 1920 1080 250
    station2_1080p25 1920 1080 250
    sunflower_1080p25 1920 1080 250
    tractor_1080p25 1920 1080 250
    ducks_take_off_420_720p50 1280 720 500
    old_town_cross_420_720p50 1280 720 500
    vidyo3_720p_60fps 1280 720 600
    vidyo4_720p_60fps 1280 720 600
    END

# Compare size and speed with x264 and x265 at equal quality, on the clips of `just bench-clips`,
# e.g. `just bench-long --threads 8`. Takes hours at one thread. Run `just build` first.
[positional-arguments]
@bench-long *args:
    python3 tools/bench_encoders.py "{{shared}}"/corpus/bench/*.y4m "$@"

# Run before publishing
ready: check lint test
