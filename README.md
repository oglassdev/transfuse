# transfuse

An experiment: a small FFmpeg-style media tool written from scratch in [Blood](https://github.com/anomalyco/blood), compared against FFmpeg for correctness and speed.

It decodes and encodes H.264 and HEVC as raw streams, without containers or audio:

```sh
transfuse decode in.264 -o out.yuv
transfuse encode in.y4m -o out.264 --crf 23
transfuse encode in.264 -o out.265 --codec hevc
```

Decoded pictures match FFmpeg's bit for bit on the conformance streams that FFmpeg decodes correctly; `just conform` lists the results.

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
