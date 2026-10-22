#!/usr/bin/env python3
"""Group consecutive WebVTT cues so each subtitle stays readable.

Whisper often emits very short (sub-2 second) subtitle cues. This script groups
consecutive cues together so each resulting subtitle is displayed for roughly
``min_duration``..``max_duration`` seconds and carries at most ``max_chars``
characters, so the screen is not flooded with text.

Grouping is greedy and forward-looking: cues are accumulated into the current
group while it would not yet exceed ``max_duration`` seconds nor ``max_chars``
characters. Oversized single cues are split across their words.
"""

import argparse
import re
import sys

TIMESTAMP_RE = re.compile(
    r"^(\d{1,2}):(\d{1,2}):(\d{1,2})(?:\.(\d{1,3}))?\s*-->\s*"
    r"(\d{1,2}):(\d{1,2}):(\d{1,2})(?:\.(\d{1,3}))?\s*(.*)$"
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
    ms = int(round((t - int(t)) * 1000))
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


def split_oversized(cue, max_duration, max_chars):
    exceeds = (cue.end - cue.start > max_duration) or (len(cue.text) > max_chars)
    if not exceeds:
        return [cue]
    words = cue.text.split()
    total_dur = cue.end - cue.start

    # Break the caption into whole-word chunks, each staying at or under
    # max_chars, so phrases are not torn apart into single-word fragments.
    slices = []
    cur, cur_len = [], 0
    for w in words:
        wlen = len(w)
        if cur and cur_len + 1 + wlen > max_chars:
            slices.append(cur)
            cur, cur_len = [], 0
        cur.append(w)
        cur_len += (1 if cur_len else 0) + wlen
    if cur:
        slices.append(cur)

    # If the duration limit would require more chunks than the caption can be
    # sensibly split into, keep it whole rather than producing word fragments.
    n = int(total_dur / max_duration) + 1
    if len(words) < n:
        return [cue]

    step = total_dur / len(slices)
    out = []
    t = cue.start
    for part in slices:
        out.append(Cue(t, t + step, " ".join(part)))
        t += step
    return out


def group_cues(cues, min_duration, max_duration, max_chars):
    grouped = []
    cur = None

    def flush():
        nonlocal cur
        if cur is not None:
            grouped.append(cur)
            cur = None

    for cue in cues:
        for piece in split_oversized(cue, max_duration, max_chars):
            if cur is None:
                cur = Cue(piece.start, piece.end, piece.text)
                continue
            merged_dur = piece.end - cur.start
            merged_len = len(cur.text) + 1 + len(piece.text)
            if merged_dur <= max_duration and merged_len <= max_chars:
                cur.end = piece.end
                cur.text += " " + piece.text
            else:
                flush()
                cur = Cue(piece.start, piece.end, piece.text)
    flush()
    return grouped


def ensure_min_duration(grouped, min_duration):
    out = []
    for i, cue in enumerate(grouped):
        if cue.end - cue.start < min_duration:
            if i + 1 < len(grouped):
                cue.end = grouped[i + 1].start
            else:
                cue.end = max(cue.end, cue.start + min_duration)
        out.append(cue)
    return out


def write_vtt(cues, stream):
    stream.write("WEBVTT\n\n")
    for c in cues:
        stream.write(f"{format_time(c.start)} --> {format_time(c.end)}\n")
        stream.write(c.text + "\n\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Input WebVTT file.")
    parser.add_argument("-o", "--output", help="Output WebVTT file (default: stdout).")
    parser.add_argument("--min-duration", type=float, default=2.0, help="Min cue duration in seconds (default: 2).")
    parser.add_argument("--max-duration", type=float, default=7.0, help="Max cue duration in seconds (default: 7).")
    parser.add_argument("--max-chars", type=int, default=80, help="Max characters per cue (default: 80).")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        text = f.read()
    cues = parse_vtt(text)
    grouped = group_cues(cues, args.min_duration, args.max_duration, args.max_chars)
    grouped = ensure_min_duration(grouped, args.min_duration)

    output = sys.stdout if not args.output else open(args.output, "w", encoding="utf-8")
    try:
        write_vtt(grouped, output)
    finally:
        if args.output:
            output.close()


if __name__ == "__main__":
    main()