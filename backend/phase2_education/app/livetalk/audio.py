"""Audio formats and small checks for LiveTalk. Audio is only passed through in memory: it is never written to disk
or logged.

Browser -> server: raw PCM, 16-bit little-endian, mono, 16 kHz, in frames of about 100 ms.
Server -> browser: raw PCM, 16-bit little-endian, mono, 24 kHz, as the provider sends it.
"""
from __future__ import annotations

import array
import sys

INPUT_RATE = 16000
OUTPUT_RATE = 24000
BYTES_PER_SAMPLE = 2
INPUT_MIME = f"audio/pcm;rate={INPUT_RATE}"

# A frame larger than one second is not a normal microphone chunk; refuse it rather than forward it.
MAX_INPUT_FRAME_BYTES = INPUT_RATE * BYTES_PER_SAMPLE
# The provider streams silence between phrases in real time. Chunks quieter than this (peak amplitude out of 32767)
# are not relayed, which saves bandwidth; the browser player simply waits for the next spoken chunk.
SILENCE_PEAK = 40


def valid_input_frame(frame: bytes) -> bool:
    return 0 < len(frame) <= MAX_INPUT_FRAME_BYTES and len(frame) % BYTES_PER_SAMPLE == 0


def input_seconds(frame: bytes) -> float:
    return len(frame) / (INPUT_RATE * BYTES_PER_SAMPLE)


def is_silent(pcm: bytes, peak: int = SILENCE_PEAK) -> bool:
    if len(pcm) < BYTES_PER_SAMPLE:
        return True
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) - len(pcm) % BYTES_PER_SAMPLE])
    if sys.byteorder == "big":
        samples.byteswap()
    return max(samples) <= peak and min(samples) >= -peak
