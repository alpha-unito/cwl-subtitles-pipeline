#!/usr/bin/env python3
"""Extract a 16kHz mono WAV from a video, plus a lead-in offset probe.

Wraps ffmpeg so a single step produces two artifacts in one pass:

1. ``audio.wav`` — the audio track downmixed to 16 kHz mono, with optional
   silence removal (both ends) for whisper.
2. ``lead.mka`` — the same audio with *only the leading* silence removed while
   preserving original timestamps (``silenceremove ... :timestamp=copy``). The
   Matroska muxer keeps those timestamps, so this tiny file's ``start_time`` is
   exactly the number of seconds of lead-in silence that was stripped from the
   WAV. The remap step reads it to re-align subtitle timestamps.

ffmpeg runs on the host (brew) so it can use VideoToolbox hardware decode.
"""

import argparse
import subprocess
import sys


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit(proc.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Input video file.")
    parser.add_argument("-o", "--output", default="audio.wav",
                        help="Output WAV filename.")
    parser.add_argument("--lead-output", default="lead.mka",
                        help="Output lead-in probe (.mka) filename.")
    parser.add_argument("--channels", type=int, default=1)
    parser.add_argument("--sample-rate", type=int, default=16000)
    parser.add_argument("--silence-removal", action="store_true", default=False,
                        help="Strip leading/trailing silence before transcription (on by default in the CWL tool).")
    parser.add_argument("--silence-threshold", type=float, default=-45.0)
    parser.add_argument("--silence-duration", type=float, default=0.5)
    parser.add_argument("--extra-audio-filter", default=None,
                        help="Optional audio filter applied before silence removal.")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="Path to ffmpeg binary.")
    args = parser.parse_args()

    common = ["-hide_banner", "-loglevel", "error", "-i", args.video,
              "-vn", "-ac", str(args.channels), "-ar", str(args.sample_rate)]

    full_chain = []
    lead_chain = []
    if args.extra_audio_filter:
        full_chain.append(args.extra_audio_filter)
        lead_chain.append(args.extra_audio_filter)
    silence_removed = args.silence_removal
    if silence_removed:
        th = args.silence_threshold
        sd = args.silence_duration
        full_chain.append(
            f"silenceremove=start_periods=1:start_threshold={th}dB:start_silence={sd},"
            f"areverse,silenceremove=start_periods=1:start_threshold={th}dB:"
            f"start_silence={sd},areverse"
        )
        lead_chain.append(
            f"silenceremove=start_periods=1:start_threshold={th}dB:"
            f"start_silence={sd}:timestamp=copy"
        )

    # Output 1: the WAV whisper will transcribe.
    cmd1 = ([args.ffmpeg, "-y"] + common + ["-c:a", "pcm_s16le"])
    if full_chain:
        cmd1 += ["-af", ",".join(full_chain)]
    cmd1 += ["-f", "wav", args.output]
    run(cmd1)

    # Output 2: timestamp-preserving lead probe (only when silence is removed).
    if silence_removed and lead_chain:
        cmd2 = ([args.ffmpeg, "-y"] + common + ["-c:a", "pcm_s16le",
                "-af", ",".join(lead_chain), "-f", "matroska", args.lead_output])
        run(cmd2)


if __name__ == "__main__":
    main()