# transfuse

An experiment: a small FFmpeg-style media tool written from scratch in [Blood](https://github.com/anomalyco/blood), compared against FFmpeg for correctness and speed.

It decodes and encodes H.264 and HEVC as raw streams, without containers or audio:

```sh
transfuse decode in.264 -o out.yuv
transfuse encode in.y4m -o out.264 --crf 23
transfuse encode in.264 -o out.265 --codec hevc
```

Decoded pictures match FFmpeg's bit for bit on the conformance streams that FFmpeg decodes correctly; `just conform` lists the results.

## Speed and size

Measured on 2026-12-23 on 8 vCPUs of an Intel Xeon Platinum 8488C, on 11 clips of about 10 seconds in 1080p and 720p that weren't used to tune the encoders. The averages hide large differences between clips.

### Encoding

Against x264 and x265 in FFmpeg n9.1, with sizes and speeds compared at equal quality. Speeds above 1x mean transfuse is faster. PSNR and SSIM are of luma, and every encoder was tuned for the one measured. Speeds are at equal PSNR.

| Codec | `--effort` | Against | Size, PSNR | Size, SSIM | Speed, 8 threads | Speed, 1 thread |
|---|---|---|---|---|---|---|
| H.264 | 0 (fastest) | x264 `medium` | 4.9% smaller | 10.9% smaller | 1.34x | 1.07x |
| H.264 | 0 | x264 `slow` | 1.8% smaller | 6.7% smaller | 1.91x | 1.65x |
| H.264 | 3 (default) | x264 `medium` | 9.9% smaller | 15.1% smaller | 0.96x | 0.66x |
| H.264 | 3 | x264 `slow` | 6.9% smaller | 11.1% smaller | 1.38x | 1.02x |
| HEVC | 0 (fastest) | x265 `medium` | 23.1% smaller | 27.8% smaller | 0.86x | 0.74x |
| HEVC | 0 | x265 `slow` | 13.6% smaller | 22.3% smaller | 1.96x | 1.94x |
| HEVC | 3 (default) | x265 `medium` | 27.4% smaller | 31.3% smaller | 0.44x | 0.34x |
| HEVC | 3 | x265 `slow` | 18.4% smaller | 26.1% smaller | 0.99x | 0.89x |

Sizes are at 8 threads. H.264 files are larger than x264's on some clips: up to 14% at effort 0 against `medium`, on moving water. The same `--crf` gives lower quality than in x264 and x265, so don't compare files made with the same number.

### Decoding

Against FFmpeg n9.1 with its assembly, on the same clips encoded by x264 (`medium`, CRF 23) and x265 (`medium`, CRF 25).

| Codec | 1 thread | 8 threads |
|---|---|---|
| H.264 | 0.81x | 1.28x |
| HEVC | 0.98x | 1.84x |

### Reproduce

```sh
just build
just bench-clips             # 8 GB
just bench-long --threads 8  # --ffmpeg PATH for an FFmpeg with libx264 and libx265
just bench-long --threads 8 --tune ssim
just bench-long --threads 1 --crf 22 32
just bench --threads 1,8 FILE.264 FILE.265
```

## Develop

You need Blood 0.0.21 in `~/.blood`, `just` and Clang 16+, preferably with the `opt` and `llvm-link` of the same LLVM: without them, the built programs are slower. FFmpeg and `rsync` are needed to compare results.

```sh
just corpus  # download the conformance streams
just clips   # download clips for bench-encode
just ready   # check, lint and test
just build   # build out/transfuse
```

## License

MIT. This covers the code, not any patents on the codecs.
