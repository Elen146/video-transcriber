# Video Transcriber for coding agents

A small, reusable speech transcription tool and agent skill for turning recordings into Markdown and JSON. It first inspects the recording and estimates the number of audio chunks locally. Nothing is uploaded by default. Optional transcription requires an explicit command and the user's own OpenAI API key.

Useful for students, independent creators and developers extracting speech from lectures, interviews and demos. No account credentials, customer data, commercial content system or private examples are included.

## Use locally

Requires Python 3.10+ and FFmpeg/FFprobe on PATH. To inspect a file, no Python packages or API key are required.

```sh
python scripts/transcribe.py recording.mp4
python scripts/transcribe.py recording.mp4 --prepare audio-chunks
```

For transcription, install the official Python SDK (`python -m pip install openai`), set your own `OPENAI_API_KEY` outside the repository, and explicitly allow audio upload to OpenAI:

```sh
python scripts/transcribe.py recording.mp4 --send-to-openai --out transcript --language en
```

The API may incur charges. Never upload recordings without permission. Output `transcript.md` and `transcript.json` retain chunk order. The tool does not claim speaker identification or exact word-level timestamps. No automatic API retries. The original recording remains unchanged. Existing output directories are not overwritten.

## Use as an agent skill

Point an agent supporting `SKILL.md` to this repository, and tell it: “Transcribe this recording. Check the file and cost before uploading.” The agent should show the local plan and request permission before sending audio.

## Tests

```sh
python -m unittest discover -s tests -v
```

Tests use generated silence and a mocked API client; they do not use a paid API or real recording. Actual cloud transcription should be tested explicitly with your own consent and credentials.

## Maintenance

Report reproducible bugs with a synthetic or non-sensitive sample. Please do not attach private recordings, transcripts or API keys.

## License

MIT. See [LICENSE](LICENSE).
