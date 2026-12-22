# transfuse

A small FFmpeg-style media tool written from scratch in the [Blood](https://github.com/anomalyco/blood) language. It is an experiment in how close Blood can get to FFmpeg, starting with H.264 and HEVC decoding.

## General guidelines

- Do not edit AGENTS.md or CLAUDE.md unless explicitly asked.
- Write codecs from the ITU-T specifications (H.264, H.265). Never read, copy or translate source code from FFmpeg, x264, x265 or any other codec implementation; the project is MIT-licensed. Running the `ffmpeg` program to compare output is fine.
- Pure Blood only: no C sources and no `ffi`.
- Blood is pre-alpha and changes often. Check syntax with `blood guide <topic>` and signatures with `blood map --sig 'std.*'` instead of relying on memory. `blood guide traps` lists common mistakes.

## Tooling

- `just check`, `just lint`, `just test` (or `just test -k <text>`), `just build`. Run `just ready` before publishing.
- `just corpus` downloads the conformance streams into `corpus/`. `corpus/`, `refs/` and `out/` are ignored by Git; keep specs and other reference material in `refs/`.
- Blood has no formatter. Follow `blood guide style` and `blood guide naming`.

## Conventions

- Both specs define decoded pictures exactly, so a decoder is correct only when every output frame matches FFmpeg's bit for bit. Close is a bug.
- Input is untrusted. Malformed streams must fail with a typed error, never trap or hang.
- Benchmark claims need numbers from release builds, with the same files and thread counts for both programs.
- Commit messages follow Conventional Commits.
