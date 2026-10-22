cwlVersion: v1.2
class: Workflow
id: main
label: Video to VTT subtitle pipeline
doc: |
  Single pipeline: MP4 -> 16kHz WAV -> raw WebVTT -> grouped WebVTT -> aligned WebVTT.

  Steps:
    1. ffmpeg: extract the audio track to a 16kHz mono PCM WAV.
    2. whisper-cli: transcribe the WAV and emit a WebVTT directly.
    3. group_vtt: merge/split cues so each subtitle stays on screen ~2-7s and
       carries at most 80 characters.
    4. remap_timestamps: shift cues forward by the lead-in silence removed in
       step 1, so subtitles align with the original video audio.

  The re-aligned, grouped WebVTT is the final output.

requirements:
  InlineJavascriptRequirement: {}
  StepInputExpressionRequirement: {}

inputs:
  video:
    type: File
    doc: Input video file (e.g. the MP4 recording).
  model:
    type: File
    doc: whisper ggml model file (e.g. ggml-large-v3-turbo.bin).
  language:
    type: string
    default: auto
    doc: Spoken language code, or 'auto' for auto-detection.
  threads:
    type: int
    default: 8
    doc: Number of threads to use during transcription.
  silence_removal:
    type: boolean
    default: true
    doc: |
      Strip silence from the audio before transcription (recommended). Whisper
      hallucinates repeated text on long runs of silence; removing dead air gives
      reliable output. This compresses the audio timeline, so the remap step
      re-aligns subtitle timestamps back to the original video timeline.
  silence_threshold:
    type: float
    default: -45.0
    doc: >
      dB level below which samples count as silence (silenceremove
      start_threshold). More negative = detect less as silence.
  silence_duration:
    type: float
    default: 0.5
    doc: >
      Minimum silence length (seconds) to remove (silenceremove start_silence).
  extra_audio_filter:
    type: string?
    doc: |
      Optional ffmpeg audio filter applied before silence removal, e.g.
      loudnorm to fix loudness (set --extra_audio_filter "loudnorm"). Default: none.
  group_min_duration:
    type: float
    default: 2.0
    doc: Minimum subtitle cue duration in seconds.
  group_max_duration:
    type: float
    default: 7.0
    doc: Maximum subtitle cue duration in seconds.
  group_max_chars:
    type: int
    default: 80
    doc: Maximum characters per subtitle cue.

steps:
  extract:
    run: clt/ffmpeg_extract.cwl
    in:
      video: video
      silence_removal: silence_removal
      silence_threshold: silence_threshold
      silence_duration: silence_duration
      extra_audio_filter: extra_audio_filter
    out: [wav, lead_mka]

  transcribe:
    run: clt/whisper_transcribe.cwl
    requirements:
      ResourceRequirement:
        coresMin: $(workflow.threads)
    in:
      audio: extract/wav
      model: model
      language: language
      threads: threads
    out: [vtt]

  group:
    run: clt/group_vtt.cwl
    in:
      vtt: transcribe/vtt
      min_duration: group_min_duration
      max_duration: group_max_duration
      max_chars: group_max_chars
    out: [grouped_vtt]

  remap:
    run: clt/remap_timestamps.cwl
    in:
      vtt: group/grouped_vtt
      lead_mka: extract/lead_mka
    out: [remapped_vtt]

outputs:
  subtitles_vtt:
    type: File
    outputSource: remap/remapped_vtt
    doc: Final re-aligned, grouped WebVTT subtitle output.