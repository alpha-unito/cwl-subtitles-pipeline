cwlVersion: v1.2
class: CommandLineTool
label: Transcribe audio with whisper
doc: |
  Transcribe an audio WAV using whisper-cli (whisper.cpp), emitting a WebVTT
  file.

  whisper-cli is resolved via PATH (no Docker): the official whisper.cpp
  container images don't run on Apple Silicon Metal (Docker on macOS runs inside
  a Linux VM, which cannot use Metal), so a container would fall back to CPU and
  transcribe far slower than the native Metal/Accelerate build. The host
  brew-installed whisper-cli uses the GPU via Metal.

requirements:
  ResourceRequirement:
    coresMin: $(inputs.threads)

baseCommand: ["whisper-cli"]

inputs:
  model:
    type: File
    inputBinding:
      position: 10
      prefix: "-m"
    doc: whisper ggml model file (e.g. ggml-large-v3-turbo.bin).
  language:
    type: string
    default: auto
    inputBinding:
      position: 20
      prefix: "-l"
    doc: Spoken language code or 'auto' for auto-detection.
  threads:
    type: int
    default: 8
    inputBinding:
      position: 30
      prefix: "-t"
      valueFrom: $(runtime.cores)
    doc: Number of threads to use during transcription (derived from ResourceRequirements.coresMin).
  audio:
    type: File
    inputBinding:
      position: 40
      prefix: "-f"
    doc: Input audio WAV file from the ffmpeg extraction step.
  output_vtt:
    type: boolean
    default: true
    inputBinding:
      position: 50
      prefix: "-ovtt"
    doc: Emit the transcription as a WebVTT file directly from whisper.
  output_stem:
    type: string
    default: transcript
    inputBinding:
      position: 60
      prefix: "-of"
    doc: Output file path stem (without extension) for generated files.

outputs:
  vtt:
    type: File
    outputBinding:
      glob: transcript.vtt
    doc: WebVTT subtitle output.