#!/usr/bin/env python3
"""Assemble pre-generated speech segments onto a precise voiceover timeline."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import wave
from pathlib import Path

SAMPLE_RATE = 48_000


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {command[0]}\n{result.stderr.strip()}")
    return result


def probe_duration(path: Path) -> float:
    result = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return float(result.stdout.strip())


def enforce_wav_duration(path: Path, duration: float) -> None:
    """Pad or trim PCM frames so container duration equals the timeline exactly."""
    with wave.open(str(path), "rb") as source:
        params = source.getparams()
        frames = source.readframes(source.getnframes())
    if params.sampwidth != 2 or params.nchannels != 1 or params.framerate != SAMPLE_RATE:
        raise ValueError("expected 48 kHz mono PCM16 WAV master")
    target_frames = round(duration * SAMPLE_RATE)
    target_bytes = target_frames * params.sampwidth
    frames = frames[:target_bytes].ljust(target_bytes, b"\0")
    temporary = path.with_name(f"{path.stem}.normalized{path.suffix}")
    with wave.open(str(temporary), "wb") as target:
        target.setparams(params)
        target.writeframes(frames)
    temporary.replace(path)


def load_timeline(path: Path) -> tuple[float, list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    duration = float(data["duration"])
    if duration <= 0:
        raise ValueError("timeline duration must be positive")
    segments = sorted(data["segments"], key=lambda item: float(item["start"]))
    previous_end = 0.0
    for position, segment in enumerate(segments, start=1):
        start = float(segment["start"])
        end = float(segment["end"])
        if not 0 <= start < end <= duration:
            raise ValueError(f"invalid window in segment {position}: {start}–{end}")
        if start < previous_end:
            raise ValueError(f"overlapping segment at {start}")
        previous_end = end
    return duration, segments


def resolve_segment_file(segments_dir: Path, segment: dict) -> Path:
    explicit = segment.get("file")
    if explicit:
        path = segments_dir / explicit
        if not path.is_file():
            raise FileNotFoundError(path)
        return path
    stem = f"{int(segment['id']):02d}"
    for suffix in (".mp3", ".wav"):
        path = segments_dir / f"{stem}{suffix}"
        if path.is_file():
            return path
    raise FileNotFoundError(f"no {stem}.mp3 or {stem}.wav in {segments_dir}")


def encode_mp3(wav_path: Path, mp3_path: Path) -> None:
    try:
        import lameenc
    except ImportError as error:
        raise RuntimeError("MP3 output requires Python package lameenc; WAV is already complete") from error

    with wave.open(str(wav_path), "rb") as source:
        if source.getframerate() != SAMPLE_RATE or source.getnchannels() != 1:
            raise ValueError("WAV master must be 48 kHz mono")
        pcm = source.readframes(source.getnframes())
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(192)
    encoder.set_in_sample_rate(SAMPLE_RATE)
    encoder.set_channels(1)
    encoder.set_quality(2)
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    mp3_path.write_bytes(encoder.encode(pcm) + encoder.flush())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeline", required=True, type=Path)
    parser.add_argument("--segments-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="Output WAV master")
    parser.add_argument("--mp3", type=Path, help="Optional 192 kbps MP3 output")
    parser.add_argument("--tail-padding", type=float, default=0.12,
                        help="Seconds reserved at each segment window's end")
    parser.add_argument("--loudnorm", type=float, default=-18.0,
                        help="Integrated loudness target; set 0 to disable loudnorm")
    args = parser.parse_args()

    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            raise RuntimeError(f"{executable} must be available on PATH")
    if args.output.suffix.lower() != ".wav":
        raise ValueError("--output must use a .wav extension")

    duration, segments = load_timeline(args.timeline)
    if not segments:
        raise ValueError("timeline contains no segments")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-t", str(duration), "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono",
    ]
    filters = []
    report_segments = []

    for index, segment in enumerate(segments, start=1):
        source = resolve_segment_file(args.segments_dir, segment)
        raw_duration = probe_duration(source)
        start = float(segment["start"])
        end = float(segment["end"])
        usable_window = max(0.05, end - start - args.tail_padding)
        tempo = max(1.0, raw_duration / usable_window)
        if tempo > 3.0:
            raise ValueError(f"segment {segment.get('id', index)} requires tempo {tempo:.3f}; revise the text/window")
        command += ["-i", str(source)]
        filters.append(
            f"[{index}:a]aresample={SAMPLE_RATE},"
            f"atempo={tempo:.6f},adelay={round(start * 1000)}:all=1[v{index}]"
        )
        report_segments.append({
            "id": segment.get("id", index),
            "file": source.name,
            "start": start,
            "end": end,
            "text": segment.get("text", ""),
            "raw_duration": round(raw_duration, 3),
            "tempo": round(tempo, 6),
        })

    mix_inputs = "[0:a]" + "".join(f"[v{index}]" for index in range(1, len(segments) + 1))
    filters.append(
        f"{mix_inputs}amix=inputs={len(segments) + 1}:duration=first:normalize=0,"
        + (f"loudnorm=I={args.loudnorm}:TP=-3:LRA=7," if args.loudnorm else "")
        + f"apad=whole_dur={duration},atrim=duration={duration},asetpts=N/SR/TB[out]"
    )
    command += [
        "-filter_complex", ";".join(filters), "-map", "[out]",
        "-c:a", "pcm_s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", str(args.output),
    ]
    run(command)
    enforce_wav_duration(args.output, duration)

    wav_duration = probe_duration(args.output)
    mp3_duration = None
    if args.mp3:
        encode_mp3(args.output, args.mp3)
        mp3_duration = probe_duration(args.mp3)

    report = {
        "timeline": str(args.timeline),
        "duration_target": duration,
        "wav": str(args.output),
        "wav_duration": round(wav_duration, 3),
        "mp3": str(args.mp3) if args.mp3 else None,
        "mp3_duration": round(mp3_duration, 3) if mp3_duration is not None else None,
        "sample_rate": SAMPLE_RATE,
        "channels": 1,
        "segments": report_segments,
    }
    report_path = args.output.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"wav": str(args.output), "mp3": str(args.mp3) if args.mp3 else None,
                      "duration": round(wav_duration, 3), "report": str(report_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
