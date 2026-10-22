#!/usr/bin/env python3
"""Re-align WebVTT subtitle timestamps to the original video timeline.

The ``extract`` step strips leading (and trailing) silence from the audio
before transcription. Whisper therefore produces timestamps relative to the
*compressed* audio, which start at ``t=0`` right when the first speech begins —
but in the original video that speech starts much later (after the removed
lead-in). The result is subtitles that appear earlier than the corresponding
audio.

The ``extract`` step also writes a tiny companion file, ``lead.mka``: the same
audio with the *head-only* silence removed while preserving the original frame
timestamps (``silenceremove ... :timestamp=copy``). ffmpeg's Matroska muxer
keeps those timestamps, so the file's ``start_time`` is exactly the number of
seconds of lead-in silence that was removed. That single, constant value is the
compressed->original offset.

This script reads that offset from ``lead.mka`` (via ffprobe) and shifts every
cue forward by it. When silence removal is disabled there is no compression and
no ``lead.mka``; the offset is zero and the input cues pass through unchanged.
"""

import argparse
import re
import subprocess
import sys

TIMESTAMP_RE = re.compile(
    r"^(\d{1,2}):(\d{1,2}):(\d{1,2})(?:\.(\d{1,3}))?\s*-->"
    r"\s*(\d{1,2}):(\d{1,2}):(\d{1,2})(?:\.(\d{1,3}))?\s*(.*)$"
)


class Cue:
    __slots__ = ("start", "end", "text")

    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text


def to_seconds(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + float(f"{int(s)}.{ms or '0'}")


def format_time(t):
    if t < 0:
        t = 0.0
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        ms = 0
        t += 1
    s = int(t) % 60
    m = (int(t) // 60) % 60
    h = int(t) // 3600
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def parse_vtt(text):
    cues = []
    start = end = None
    buf = []
    for line in text.splitlines():
        m = TIMESTAMP_RE.match(line)
        if m:
            start = to_seconds(*map(int, m.group(1, 2, 3, 4)))
            end = to_seconds(*map(int, m.group(5, 6, 7, 8)))
            buf = []
        elif start is not None and line.strip():
            buf.append(line.strip())
        elif start is not None and not line.strip() and buf:
            cues.append(Cue(start, end, " ".join(buf)))
            start = None
            buf = []
    if start is not None and buf:
        cues.append(Cue(start, end, " ".join(buf)))
    return cues


def read_lead_offset(ffprobe, lead_mka):
    """Seconds of lead-in silence removed, taken from lead.mka's start_time."""
    out = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=start_time",
         "-of", "default=noprint_wrappers=1:nokey=1", lead_mka],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise RuntimeError("ffprobe failed in remap_timestamps:\n" + out.stderr)
    value = out.stdout.strip()
    return float(value) if value else 0.0


def write_vtt(cues, stream):
    stream.write("WEBVTT\n\n")
    for c in cues:
        stream.write(f"{format_time(c.start)} --> {format_time(c.end)}\n")
        stream.write(c.text + "\n\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Input WebVTT file (grouped or raw).")
    parser.add_argument("-o", "--output", help="Output WebVTT file (default: stdout).")
    parser.add_argument("--lead-mka",
                        help="lead.mka produced by the extract step; its start_time "
                             "is the lead-in silence offset. Omit for a zero offset.")
    parser.add_argument("--ffprobe", default="ffprobe", help="Path to ffprobe binary.")
    args = parser.parse_args()

    offset = read_lead_offset(args.ffprobe, args.lead_mka) if args.lead_mka else 0.0

    with open(args.input, "r", encoding="utf-8") as f:
        text = f.read()
    cues = parse_vtt(text)
    for c in cues:
        c.start += offset
        c.end += offset

    output = sys.stdout if not args.output else open(args.output, "w", encoding="utf-8")
    try:
        write_vtt(cues, output)
    finally:
        if args.output:
            output.close()


if __name__ == "__main__":
    main()