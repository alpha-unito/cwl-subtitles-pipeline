cwlVersion: v1.2
class: CommandLineTool
label: Re-align subtitle timestamps to the original video timeline
doc: |
  Shift WebVTT subtitle cues forward by the number of seconds of leading
  silence that the ffmpeg ``extract`` step removed, so subtitles line up with
  the original video audio.

  ``extract`` strips lead-in (and trailing) silence before transcription, so
  whisper emits timestamps relative to the compressed audio and they run ahead
  of the real audio. The extract step also writes ``lead.mka`` whose start_time
  is the exact removed head offset; this step reads it and adds it to every cue.

  Runs on the host (no container) because it shells out to the brew-installed
  ffprobe to read the offset. When no ``lead_mka`` is supplied (silence removal
  was off), the offset is zero and cues pass through unchanged.

requirements:
  - class: InlineJavascriptRequirement

baseCommand: ["python3"]

inputs:
  script:
    type: File
    default:
      location: ../scripts/remap_timestamps.py
      class: File
    inputBinding:
      position: 1
    doc: The re-alignment script.
  vtt:
    type: File
    inputBinding:
      position: 10
    doc: Input grouped WebVTT subtitle file.
  lead_mka:
    type: File?
    inputBinding:
      position: 20
      prefix: "--lead-mka"
    doc: |-
      lead.mka produced by the extract step; its start_time is the lead-in
      silence offset. Omit to apply a zero offset.
  output:
    type: string
    default: remapped.vtt
    inputBinding:
      position: 30
      prefix: "-o"
    doc: Output re-aligned WebVTT filename.

outputs:
  remapped_vtt:
    type: File
    outputBinding:
      glob: $(inputs.output)
    doc: Re-aligned WebVTT subtitle output.