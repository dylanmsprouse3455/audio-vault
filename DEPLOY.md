# Deploy Audio Vault to GitHub and Render

## 1. Push to GitHub

Create a new empty GitHub repository, then run:

```bash
cd ~/audio_vault
git remote add origin git@github.com:YOUR-GITHUB-USER/audio-vault.git
git branch -M main
git push -u origin main
```

If you use HTTPS instead of SSH:

```bash
git remote add origin https://github.com/YOUR-GITHUB-USER/audio-vault.git
git branch -M main
git push -u origin main
```

## 2. Create a Render Web Service

1. Go to Render.
2. Choose **New +**.
3. Choose **Web Service**.
4. Connect the GitHub repo.
5. Use these settings:

```text
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: gunicorn app:app
```

The included `Procfile` also contains:

```text
web: gunicorn app:app
```

## 3. Environment Variables

Set this Render environment variable:

```text
AUDIO_VAULT_SECRET_KEY=use-a-long-random-secret-here
```

Optional:

```text
FLASK_DEBUG=0
```

Do not set `PORT` manually on Render. Render provides it.

## 4. Runtime Data

Audio Vault archives generated recordings and transcripts at runtime. These are intentionally not committed:

```text
data/archive.json
data/transcripts/
static/audio/archive/
static/audio/saved/
static/audio/voice_samples/
```

On Render's free/standard filesystem, runtime files may not be permanent across deploys or restarts unless persistent storage is configured. For a production-grade public tool, add persistent storage or external object storage before relying on archives long term.

## 5. Local Run

```bash
cd ~/audio_vault
source .venv/bin/activate
python app.py
```

Local URL:

```text
http://127.0.0.1:5055
```
