#!/usr/bin/env python3
"""Inspect and prepare speech recordings locally; optionally transcribe with OpenAI."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

MAX_BYTES = 24_000_000
BITRATE = 64_000


def inspect(source: Path) -> float:
    if not source.is_file():
        raise ValueError('Input must be a regular file.')
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type', '-of', 'json', str(source)], check=True, capture_output=True, text=True)
    info = json.loads(result.stdout)
    if not any(s.get('codec_type') == 'audio' for s in info.get('streams', [])):
        raise ValueError('The file has no audio stream.')
    duration = float(info['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Recording duration is unknown or invalid.')
    return duration


def plan(duration: float, seconds: int) -> dict[str, Any]:
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('Duration must be positive and finite.')
    if not 30 <= seconds <= 1800:
        raise ValueError('Chunk duration must be 30–1800 seconds.')
    chunks = math.ceil(duration / seconds)
    return {'duration_seconds': round(duration, 3), 'chunk_seconds': seconds, 'chunks': chunks, 'approx_audio_bytes': math.ceil(duration * BITRATE / 8), 'network_requests': 0}


def prepare(source: Path, folder: Path, seconds: int) -> list[Path]:
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', str(source), '-map', '0:a:0', '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '64k', '-f', 'segment', '-segment_time', str(seconds), '-reset_timestamps', '1', str(folder / 'part-%05d.mp3')], check=True, capture_output=True)
    parts = sorted(folder.glob('part-*.mp3'))
    if not parts or any(not p.stat().st_size or p.stat().st_size >= MAX_BYTES for p in parts):
        raise ValueError('Audio preparation failed or a chunk is too large. Use shorter chunks.')
    return parts


def transcribe_parts(client: Any, parts: list[Path], model: str, language: str | None) -> list[str]:
    result = []
    for part in parts:
        with part.open('rb') as audio:
            opts = {'model': model, 'file': audio, 'response_format': 'json'}
            if language:
                opts['language'] = language
            response = client.audio.transcriptions.create(**opts)
        result.append(str(response.text).strip())
    return result


def write_results(output: Path, parts: list[str]) -> None:
    # A fresh output directory avoids overwriting previous work.
    output.mkdir(parents=True, exist_ok=False)
    text = '\n\n'.join(f'## Part {i}\n\n{part or "[No speech returned]"}' for i, part in enumerate(parts, 1))
    (output / 'transcript.md').write_text('# Transcript\n\n' + text + '\n', encoding='utf-8')
    (output / 'transcript.json').write_text(json.dumps({'parts': parts}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--chunk-seconds', type=int, default=600)
    parser.add_argument('--prepare', type=Path, help='Write local audio chunks to a new directory; no network')
    parser.add_argument('--send-to-openai', action='store_true', help='Explicitly permit paid audio upload and transcription')
    parser.add_argument('--out', type=Path, help='New directory for transcript files (required for upload)')
    parser.add_argument('--model', default='gpt-4o-mini-transcribe')
    parser.add_argument('--language')
    args = parser.parse_args()
    try:
        source = args.source.expanduser().resolve(strict=True)
        duration = inspect(source)
        report = plan(duration, args.chunk_seconds)
        if args.prepare and args.send_to_openai:
            raise ValueError('Use either --prepare or --send-to-openai, not both.')
        if args.out and not args.send_to_openai:
            raise ValueError('--out requires --send-to-openai.')
        if args.prepare:
            output = args.prepare.expanduser().resolve()
            output.mkdir(parents=True, exist_ok=False)
            report['prepared_chunks'] = len(prepare(source, output, args.chunk_seconds))
        elif args.send_to_openai:
            if not args.out or args.out.exists():
                raise ValueError('Supply an unused output directory with --out.')
            if not os.environ.get('OPENAI_API_KEY'):
                raise ValueError('Set OPENAI_API_KEY in your environment.')
            from openai import OpenAI
            with tempfile.TemporaryDirectory(prefix='speech-chunks-') as folder:
                parts = prepare(source, Path(folder), args.chunk_seconds)
                report['network_requests'] = len(parts)
                result = transcribe_parts(OpenAI(max_retries=0), parts, args.model, args.language)
                write_results(args.out.expanduser().resolve(), result)
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, ImportError) as exc:
        # Do not echo command arguments or provider responses containing private file names or secrets.
        print(f'Error: {type(exc).__name__}: check input, FFmpeg, options and output directory.', file=sys.stderr)
        return 1
    except Exception:
        print('Transcription failed. Check provider availability and usage before retrying; no automatic retry was made.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
