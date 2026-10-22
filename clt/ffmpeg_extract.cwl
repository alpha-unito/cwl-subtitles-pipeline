cwlVersion: v1.2
class: CommandLineTool
label: Extract audio track from video
doc: |
  Extract the audio stream from a video into a 16kHz mono PCM WAV suitable for
  whisper transcription, and (when silence removal is on) a tiny lead-in probe.

  Runs ffmpeg on the host (brew-installed, resolved via PATH, no Docker). The
  brew build can use Apple's VideoToolbox hardware decoders; the container build
  runs inside a Linux VM where those aren't available, so it decodes on CPU.
  Host ffmpeg is used for that reason (and it matches the whisper step, which
  also runs on the host).

  This is a lightweight python wrapper around ffmpeg (scripts/extract_audio.py)
  because a single step produces TWO files: the transcription WAV (head+tail
  silence stripped) and a timestamp-preserving `lead.mka` whose start_time is
  the exact lead-in offset the remap step needs.

requirements:
  - class: InlineJavascriptRequirement

baseCommand: ["python3"]

inputs:
  script:
    type: File
    default:
      location: ../scripts/extract_audio.py
      class: File
    inputBinding:
      position: 1
    doc: The ffmpeg wrapper script.
  video:
    type: File
    inputBinding:
      position: 10
    doc: Input video file (e.g. the MP4 recording).
  channels:
    type: int
    default: 1
    inputBinding:
      position: 20
      prefix: "--channels"
    doc: Output audio channels (mono).
  sample_rate:
    type: int
    default: 16000
    inputBinding:
      position: 30
      prefix: "--sample-rate"
    doc: Output audio sample rate in Hz.
  silence_removal:
    type: boolean
    default: true
    inputBinding:
      position: 40
      prefix: "--silence-removal"
    doc: |
      Whether to strip leading/trailing silence before transcription (default
      on). Whisper hallucinates repeated phrases on long runs of dead air (e.g.
      a quiet lead-in), so stripping it is usually needed for reliable output.
      The ``--silence-removal`` flag is emitted when true and omitted when false.
      NOTE: stripping silence compresses the audio timeline; the remap step reads
      the emitted lead.mka to re-align subtitle timestamps to the original video.
  silence_threshold:
    type: float?
    default: -45.0
    inputBinding:
      position: 50
      prefix: "--silence-threshold"
    doc: >
      Level (dB) below which samples are treated as silence, used as
      silenceremove start_threshold. More negative detects less silence.
  silence_duration:
    type: float?
    default: 0.5
    inputBinding:
      position: 60
      prefix: "--silence-duration"
    doc: >
      Minimum silence length (seconds) to remove, used as silenceremove
      start_silence. Only gaps at least this long are removed.
  extra_audio_filter:
    type: string?
    inputBinding:
      position: 70
      prefix: "--extra-audio-filter"
    doc: |
      Optional ffmpeg audio filter applied before the automatic silence removal
      (e.g. loudnorm to normalize loudness). Default: none.
  output:
    type: string
    default: audio.wav
    inputBinding:
      position: 80
      prefix: "-o"
    doc: Output audio filename.
  lead_output:
    type: string
    default: lead.mka
    inputBinding:
      position: 90
      prefix: "--lead-output"
    doc: Output timestamp-preserving lead-in probe filename.

outputs:
  wav:
    type: File
    outputBinding:
      glob: $(inputs.output)
    doc: Extracted 16kHz mono PCM audio track.
  lead_mka:
    type: File?
    outputBinding:
      glob: $(inputs.lead_output)
    doc: |-
      Timestamp-preserving audio probe whose start_time is the lead-in silence
      offset. Null when silence removal is off.