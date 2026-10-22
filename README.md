# Video → VTT subtitle pipeline

Turns a lecture video into a grouped WebVTT subtitle file. The pipeline has
four stages, each chosen for a specific reason:

1. **`ffmpeg` extracts a 16 kHz mono audio track.** `whisper` is a speech model
   that works best on low-rate, single-channel audio, so the video is reduced
   to a small, clean WAV before transcription. This also strips silence
   (optional, on by default) to avoid the repeated-text hallucinations whisper
   produces on long stretches of dead air.
2. **`whisper` transcribes the audio to WebVTT.** It emits a raw transcript with
   a subtitle cue for roughly every short speech segment, which is often too
   fine-grained to read comfortably.
3. **A grouping step merges/splits cues** so each subtitle stays on screen for
   roughly 2–7 s and carries at most 80 characters. Short cues are joined into
   readable lines, overly long ones are split, so the text follows the speech
   without flooding the screen.
4. **A re-alignment step shifts cue timestamps** forward by the lead-in silence
   that step 1 removed, so subtitles line up with the original video audio
   (without this, subtitles would run ahead of the real audio).

The result is a WebVTT file named `remapped.vtt`. Each entry is a standard
WebVTT cue — a timestamped subtitle line (or line pair) covering a single
on-screen caption.

## What you need

- macOS (Apple Silicon / M-series supported)
- **`whisper-cli`** (whisper.cpp) and **`ffmpeg`** on your PATH — see "Install the tools" below
- a **whisper model** file (`models/ggml-large-v3-turbo.bin`) — download it from
  a pre-trained whisper.cpp model release; it is not included in the repo (see
  "Download the model" below)
- your **video** (e.g. `meeting_recording.mp4`)

## 1. Install the tools

Create a Python virtual environment and install the runner:

```bash
python3 -m venv .venv
.venv/bin/pip install "streamflow==0.2.0rc3"
```

`cwl-runner` (from StreamFlow) is the runner this project uses. Every step
(`extract`, `transcribe`, `group`, `remap`) runs on the host (installed via
Homebrew), so the binaries must be available on your `PATH`.

**ffmpeg** (used to pull the audio track out of the video):

```bash
brew install ffmpeg
```

Verify it is on your PATH:

```bash
ffmpeg -version
```

**`whisper-cli`** (whisper.cpp, used to transcribe the audio), which is a
separate install:

```bash
brew install whisper.cpp
```

Verify it is on your PATH:

```bash
whisper-cli --help
```

If either command is not found after installing, ensure Homebrew's `bin`
directory is on your `PATH`.

## 2. Download the model

The model is **not** uploaded to GitHub — it must be downloaded separately
from a pre-trained whisper.cpp model release. Create the `models/` directory
and fetch `ggml-large-v3-turbo.bin` (the same file referenced in `inputs.yml`):

```bash
mkdir -p models
curl -L -o models/ggml-large-v3-turbo.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

Any whisper.cpp `ggml-*.bin` model you prefer also works — just point `model:
path` in `inputs.yml` at whatever file you download. Keep it in a path without
spaces (see "Notes").

> The model file (`models/ggml-large-v3-turbo.bin`) is intentionally not part
> of this git repository; `whisper-cli` loads it from your local `models/`
> directory at runtime.

## 3. Prepare your inputs

Create `inputs.yml` (it is not included in the repo) and point it at your model
and video:

```yaml
video:
  class: File
  path: meeting_recording.mp4
model:
  class: File
  path: models/ggml-large-v3-turbo.bin
language: it
threads: 8
```

- `video` / `model` — paths to your own files.
- `language` — spoken language code, or `auto` to auto-detect.
- `threads` — how many CPU threads whisper uses (fed into the tool's resource request).

## 4. Run it

```bash
rm -rf out
.venv/bin/cwl-runner --outdir out main.cwl inputs.yml
```

Your subtitles are written to **`remapped.vtt`** in the directory you pass to
`--outdir` (with the command above, that is `out/remapped.vtt`).

## Tuning

To change any setting, add it to `inputs.yml` and rerun.

| Input | Default | Purpose |
| --- | --- | --- |
| `language` | `auto` | Spoken language code, or auto-detect |
| `threads` | `8` | whisper worker threads (CPU cores requested for the transcribe step) |
| `silence_removal` | `true` | Strip silence before transcription (recommended; fixes whisper hallucinations) |
| `silence_threshold` | `-45.0` | dB below which samples count as silence; more negative detects less |
| `silence_duration` | `0.5` | Minimum silence length (s) to remove |
| `extra_audio_filter` | (none) | Extra ffmpeg audio filter applied first, e.g. `loudnorm` |
| `group_min_duration` | `2.0` | Minimum subtitle cue duration (s) |
| `group_max_duration` | `7.0` | Maximum subtitle cue duration (s) |
| `group_max_chars` | `80` | Max characters per cue |

Most inputs are optional and fall back to their defaults; only add the ones you
want to change.

Example — detect silence more aggressively and normalize loudness, so `inputs.yml`
becomes:

```yaml
video:
  class: File
  path: meeting_recording.mp4
model:
  class: File
  path: models/ggml-large-v3-turbo.bin
language: it
threads: 8
silence_threshold: -50.0
silence_duration: 0.6
extra_audio_filter: loudnorm
```

Set `silence_removal: false` to skip silence removal entirely (only if your
audio has no quiet lead-in).

## Notes

- **No spaces in file paths.** All input files (video, model, and any other
  referenced files) must live in paths **without spaces** — the pipeline rejects
  filenames with spaces. Keep everything in e.g. `meeting_recording.mp4`,
  `models/ggml-large-v3-turbo.bin`.
- **Subtitles are re-aligned to the video.** Stripping silence compresses the
  audio that whisper sees, so the raw transcript runs ahead of the video; the
  final `remap_timestamps` step shifts every cue forward by the exact lead-in
  removed, so subtitle timestamps line up with the original video audio.

## License

This project is licensed under the
[Apache License 2.0](LICENSE).