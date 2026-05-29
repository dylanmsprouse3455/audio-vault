# Audio Vault by DS Digital Designs

Audio Vault is a free DS Digital Designs tool that turns saved writing into listenable audio.

Paste notes, drafts, essays, project thoughts, or saved writing. Audio Vault creates a recording that can be played in the browser and downloaded.

## Public Flow

Intro -> Write -> Loading -> Listen

Users can:

- Listen to a DS Digital Designs intro
- Choose a descriptive voice
- Paste or type text
- Create audio
- Play the result in the browser
- Download audio
- Start over

## Privacy Note

Do not submit private or sensitive information. Submitted text and generated audio may be saved by DS Digital Designs for quality review, tool improvement, and abuse prevention.

Generated recordings and transcripts are runtime data and are intentionally ignored by Git.

## Local Setup

```bash
cd ~/audio_vault
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Local URL:

```text
http://127.0.0.1:5055
```

Phone over Tailscale:

```text
http://100.118.56.21:5055
```

## Render

Render runs the app with Gunicorn using the included `Procfile`.

```text
web: gunicorn app:app
```

The app uses Render's `PORT` environment variable in production. Locally, it falls back to port `5055`.
