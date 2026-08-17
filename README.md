# Voice-driven Vikunja task creation

This workspace now contains a small helper that can:

- capture speech from your microphone,
- translate local-language speech to English,
- create a Vikunja task in Vikunja.

## Prerequisites

1. Make sure Vikunja is running on port 3456.
2. Install Python dependencies:
   - `pip install -r requirements.txt`
3. Copy the sample environment file and update it:
   - `cp .env.example .env`
4. Fill in the required values in `.env`:
   - `VIKUNJA_BASE_URL`
   - `VIKUNJA_API_TOKEN` (required for this container)

## Usage

Run the CLI with a microphone:

```bash
python voice_task.py
```

The script will:
- listen for speech input,
- try to translate it to English,
- create a Vikunja task.
