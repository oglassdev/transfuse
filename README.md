# transfuse

An experiment: a small FFmpeg-style media tool written from scratch in [Blood](https://github.com/anomalyco/blood), compared against FFmpeg for correctness and speed.

It starts with H.264 and HEVC decoding from raw `.h264` and `.h265` files. Nothing decodes yet.

## Develop

You need Blood 0.0.19 in `~/.blood`, `just` and Clang 16+, preferably with the `opt` and `llvm-link` of the same LLVM: without them, the built programs are slower. FFmpeg and `rsync` are needed to compare results.

```sh
just corpus  # download the conformance streams
just clips   # download clips for bench-encode
just ready   # check, lint and test
just build   # build out/transfuse
```

## License

MIT. This covers the code, not any patents on the codecs.
