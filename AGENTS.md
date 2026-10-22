# AGENTS.md

Guidance for AI coding agents and human contributors working in this repo.
This file covers **how the code works** and the constraints you must respect.
For setup, tuning, and running instructions, read [`README.md`](README.md).

## What the pipeline does

`main.cwl` is a **generic** workflow — no video-specific values are hard-coded;
every tuning knob is a top-level input passed straight through to a tool. It
wires four `clt/*.cwl` tools:

```
extract (ffmpeg)            # python wrapper scripts/extract_audio.py
  video + silence_* + extra_audio_filter -> wav (16kHz mono) + lead.mka
transcribe (whisper-cli)
  wav + model + language + threads       -> vtt (WebVTT)
group (python3 scripts/group_vtt.py)
  vtt + group_*                          -> grouped_vtt
remap (python3 scripts/remap_timestamps.py)
  grouped_vtt + lead_mka                 -> remapped_vtt  (final output)
```

All four steps run on the **host** with brew-installed tooling (no containers,
no `streamflow.yml`). This is deliberate: brew ffmpeg can use Apple's
VideoToolbox decoders and brew whisper-cli can use Apple Silicon Metal, both of
which are unavailable/CPU-only inside a container.

### The `threads` -> `runtime.cores` plumbing

`threads` (a workflow input) must end up as `whisper-cli -t N`. It travels two
hop-ups:

1. The `transcribe` step sets `requirements: ResourceRequirement: coresMin:
   $(workflow.threads)` and passes `threads` to the tool.
2. `clt/whisper_transcribe.cwl` re-declares `coresMin: $(inputs.threads)`
   (with `default: 8`, so the tool is standalone-usable) and binds the `-t`
   argument via `valueFrom: $(runtime.cores)`.

So the input flows into `coresMin`, StreamFlow derives `runtime.cores` from it,
and the command line uses `runtime.cores` — not the raw input. If you touch
this, keep the tool default present and the workflow->tool override correct.

## Layout

```
main.cwl                # single workflow (entry point)
clt/                    # CWL CommandLineTool definitions
  ffmpeg_extract.cwl      # runs scripts/extract_audio.py
  whisper_transcribe.cwl  # whisper-cli
  group_vtt.cwl           # runs scripts/group_vtt.py
  remap_timestamps.cwl    # runs scripts/remap_timestamps.py
scripts/                # python helpers called by the tools
  extract_audio.py        # ffmpeg -> wav (+ lead.mka when silence removed)
  group_vtt.py
  remap_timestamps.py
models/                 # (user-supplied) whisper ggml model
meeting_recording.mp4   # (user-supplied) input video; NOT in the repo
inputs.yml              # (user-created) job file; NOT in the repo
```

`inputs.yml` (and the video/model) are **not in the repo** — created locally
from the README example. It is the canonical job file: pass it to every run.
There is no `config.yml`; do not re-create it. `out/` is regenerated per run
(`rm -rf out`) and is not under version control.

## Running and validating

- `cwl-runner` is **StreamFlow `0.2.0rc3`** — the only engine installed. It is
  invoked directly (no `--streamflow-file`; there is no `streamflow.yml`).
- StreamFlow's `cwl-runner` does **not** accept inline `--<name> <value>`
  arguments; all overrides go in `inputs.yml`.
- Validate before running: `.venv/bin/cwl-runner --validate main.cwl`.
- Useful standalone entry points:
  `python3 scripts/group_vtt.py transcript.vtt -o grouped.vtt` and
  `python3 scripts/remap_timestamps.py grouped.vtt --lead-mka lead.mka -o aligned.vtt`.

## Gotchas

- **Silence removal compresses the timeline; `remap` re-aligns it.**
  `ffmpeg_extract` strips lead-in/trailing silence before transcription (a
  whisper-hallucination fix), so whisper timestamps run ahead of the real
  audio. When stripping is on, the extract step also writes a tiny `lead.mka`
  probe whose `start_time` is the exact head offset; `remap_timestamps` reads
  that and shifts every cue forward. When silence removal is off there is no
  compression, so no `lead.mka` and the offset is zero. If you change the
  extract silence filter, keep the `lead.mka` head-filter in sync.
- **Spaceless paths.** No input file path (video, model, or referenced file) may
  contain spaces. This is also documented in README Notes.
- **`silence_removal` is a boolean** (workflow input and tool input, default
  `true`). It binds to the `--silence-removal` flag with no `valueFrom`: the
  flag is emitted when `true` and omitted when `false`. Don't reintroduce the
  dropped-false-boolean workaround (a `false` boolean never emits a flag in
  CWL).

## Development conventions

- `clt/*.cwl` style: `cwlVersion: v1.2`, `doc` blocks, explicit
  `requirements`/`baseCommand`, bounded `inputBinding` positions.
- Use `$(...)` shorthand for CWL expressions (e.g. `$(workflow.threads)`), not
  `${ return ...; }`.
- Tools run on the host; no `DockerRequirement` and no container deployment.
- After changing the pipeline or README, regenerate `out/remapped.vtt` and
  sanity-check it contains real transcript content (not hallucinated filler).