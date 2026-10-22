cwlVersion: v1.2
class: CommandLineTool
label: Group subtitles to readable durations
doc: |
  Group consecutive WebVTT cues so each subtitle stays on screen for
  approximately min_duration..max_duration seconds and carries at most
  max_chars characters, avoiding flooding the screen.

  Runs the script's python3 on the host (brew-installed), like the extract,
  transcribe, and remap steps — no container needed. The whole pipeline now runs
  natively with local tooling.

requirements:
  - class: InlineJavascriptRequirement

baseCommand: ["python3"]

inputs:
  script:
    type: File
    default:
      location: ../scripts/group_vtt.py
      class: File
    inputBinding:
      position: 1
    doc: The post-processing script.
  vtt:
    type: File
    inputBinding:
      position: 10
    doc: Input WebVTT whisper transcript.
  output:
    type: string
    default: grouped.vtt
    inputBinding:
      position: 20
      prefix: "-o"
    doc: Output grouped WebVTT filename.
  min_duration:
    type: float
    default: 2.0
    inputBinding:
      position: 30
      prefix: "--min-duration"
    doc: Minimum cue duration in seconds.
  max_duration:
    type: float
    default: 7.0
    inputBinding:
      position: 40
      prefix: "--max-duration"
    doc: Maximum cue duration in seconds.
  max_chars:
    type: int
    default: 80
    inputBinding:
      position: 50
      prefix: "--max-chars"
    doc: Maximum characters per cue.

outputs:
  grouped_vtt:
    type: File
    outputBinding:
      glob: grouped.vtt
    doc: Grouped WebVTT subtitle output.