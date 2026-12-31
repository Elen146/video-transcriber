---
name: video-transcriber
description: Inspect and transcribe local audio or video into Markdown and JSON. Estimate and prepare speech chunks offline first; upload only with explicit user permission.
---

# Video Transcriber

1. Confirm the input exists. Never change or delete the recording.
2. Run `python scripts/transcribe.py INPUT` from this skill directory. It reports duration, estimated compressed size and planned chunks without uploading anything.
3. If the user wants only audio extraction, use `--prepare NEW_DIRECTORY`; this stays local.
4. For real transcription, explain that audio will be uploaded to OpenAI, that an API key and paid usage may be needed, and get explicit consent. A ChatGPT subscription alone does not supply API credits. Use only an environment variable for the key. Never print it.
5. After consent, run `python scripts/transcribe.py INPUT --send-to-openai --out NEW_DIRECTORY`. Optional `--language ru` and `--model MODEL`. Report transcript and JSON paths. Flag uncertain speech; do not invent content.
6. Do not retry a failed paid operation blindly. Check costs and the user's authorization first.
