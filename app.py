import asyncio
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import edge_tts
from flask import Flask, abort, redirect, render_template, request, send_from_directory, session, url_for

APP_DIR = Path(__file__).parent
AUDIO_DIR = APP_DIR / "static" / "audio"
ARCHIVE_AUDIO_DIR = AUDIO_DIR / "archive"
VOICE_SAMPLE_DIR = AUDIO_DIR / "voice_samples"
DATA_DIR = APP_DIR / "data"
ARCHIVE_FILE = DATA_DIR / "archive.json"
TEMP_DIR = APP_DIR / "temp"
TRANSCRIPT_ARCHIVE_DIR = DATA_DIR / "transcripts" / "archive"

for directory in (AUDIO_DIR, ARCHIVE_AUDIO_DIR, VOICE_SAMPLE_DIR, DATA_DIR, TEMP_DIR, TRANSCRIPT_ARCHIVE_DIR):
    directory.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("AUDIO_VAULT_SECRET_KEY", "dev-audio-vault-change-me")

DEFAULT_VOICE = "en-US-GuyNeural"
WELCOME_FILENAME = "ds-digital-designs-welcome.mp3"
WELCOME_TEXT = """
Welcome to Audio Vault by DS Digital Designs.

This free tool was built for people who save ideas, notes, project thoughts, journal entries, and meaningful pieces of writing, but do not always have time to sit down and reread everything.

Audio Vault turns saved text into listenable audio, so your notes can become something you revisit while driving, cleaning, walking, planning, or just resetting your mind.

The goal is simple: take information that would normally sit forgotten in a folder, and turn it into something useful again.

At DS Digital Designs, we believe good tools do not have to be complicated. A good tool should remove friction, make information easier to use, and help people move from scattered thoughts to clear action.

Audio Vault is one example of that idea. Paste your notes, choose a voice, create audio, and press play.

This is your writing, your ideas, and your context, turned into something you can actually hear and reuse.
""".strip()

VOICES = [
    {"id": "en-US-GuyNeural", "label": "Calm Male Narrator", "description": "Steady, clear, and simple. Good for notes, essays, and general listening."},
    {"id": "en-US-DavisNeural", "label": "Professional Briefing Voice", "description": "Clean and direct. Good for business notes, project updates, and reports."},
    {"id": "en-US-SteffanNeural", "label": "Audiobook Male Voice", "description": "Smooth and polished. Good for long-form writing and reflective essays."},
    {"id": "en-US-AndrewNeural", "label": "Warm Male Guide", "description": "Friendly and balanced. Good for welcome messages and personal notes."},
    {"id": "en-US-JennyNeural", "label": "Clear Female Assistant", "description": "Bright and easy to understand. Good for quick notes and simple instructions."},
    {"id": "en-US-AriaNeural", "label": "Polished Female Narrator", "description": "Smooth and expressive. Good for essays, educational content, and presentations."},
    {"id": "en-US-AvaNeural", "label": "Soft Female Narrator", "description": "Gentle and clear. Good for calm reflections and personal writing."},
    {"id": "en-US-EmmaNeural", "label": "Modern Female Voice", "description": "Natural and clean. Good for saved notes, summaries, and casual narration."},
    {"id": "en-GB-RyanNeural", "label": "British Male Narrator", "description": "Crisp and composed. Good for polished narration and formal writing."},
    {"id": "en-GB-SoniaNeural", "label": "British Female Narrator", "description": "Smooth and professional. Good for educational and polished audio."},
    {"id": "en-AU-WilliamNeural", "label": "Australian Male Narrator", "description": "Relaxed and conversational. Good for casual essays and friendly guides."},
    {"id": "en-AU-NatashaNeural", "label": "Australian Female Narrator", "description": "Clean and pleasant. Good for notes, reflections, and general audio."},
    {"id": "en-CA-LiamNeural", "label": "Canadian Male Narrator", "description": "Steady and natural. Good for reports, notes, and long-form listening."},
    {"id": "en-CA-ClaraNeural", "label": "Canadian Female Narrator", "description": "Balanced and clear. Good for professional or educational content."},
]
VOICE_BY_ID = {voice["id"]: voice for voice in VOICES}
VOICE_SAMPLE_TEXT = "This is a quick sample from Audio Vault by DS Digital Designs. Choose this voice if it feels right for your recording."


def safe_slug(value):
    value = (value or "audio-note").strip()
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value)
    value = value.strip("-").lower()
    return value or "audio-note"


def safe_filename(filename):
    filename = Path(filename or "").name
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", filename):
        return ""
    return filename


def make_filename(title):
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"{timestamp}-{safe_slug(title)}.mp3"


def clean_display_title(title):
    title = (title or "Untitled Audio").strip()
    title = re.sub(r"\.mp3$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"^\d{8}-\d{6}-", "", title)
    title = title.replace("-", " ").strip()
    return title or "Untitled Audio"


def estimate_minutes(text):
    words = len(text.split())
    if words == 0:
        return "0 min"
    return f"{max(1, round(words / 150))} min"


def get_voice(voice_id):
    return VOICE_BY_ID.get(voice_id, VOICE_BY_ID[DEFAULT_VOICE])


def voice_sample_filename(voice_id):
    return f"{safe_slug(voice_id)}-sample.mp3"


def load_archive():
    if not ARCHIVE_FILE.exists():
        return []
    try:
        data = json.loads(ARCHIVE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_archive(items):
    ARCHIVE_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def append_archive_item(item):
    archive = load_archive()
    archive.append(item)
    save_archive(archive)


async def make_audio(text, voice, output_path):
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(output_path))


def split_text_into_chunks(text, max_chars=4000):
    text = text.strip()
    if len(text) <= max_chars:
        return [text]

    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []
    current = ""

    def flush_current():
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
            current = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        if len(paragraph) > max_chars:
            flush_current()
            sentence_chunk = ""
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                sentence = sentence.strip()
                if not sentence:
                    continue
                if len(sentence) > max_chars:
                    if sentence_chunk.strip():
                        chunks.append(sentence_chunk.strip())
                        sentence_chunk = ""
                    for index in range(0, len(sentence), max_chars):
                        piece = sentence[index:index + max_chars].strip()
                        if piece:
                            chunks.append(piece)
                    continue
                if len(sentence_chunk) + len(sentence) + 1 <= max_chars:
                    sentence_chunk += (" " if sentence_chunk else "") + sentence
                else:
                    chunks.append(sentence_chunk.strip())
                    sentence_chunk = sentence
            if sentence_chunk.strip():
                chunks.append(sentence_chunk.strip())
            continue

        if len(current) + len(paragraph) + 2 <= max_chars:
            current += ("\n\n" if current else "") + paragraph
        else:
            flush_current()
            current = paragraph

    flush_current()
    return chunks


async def make_audio_parts(chunks, voice, temp_paths):
    for chunk, temp_path in zip(chunks, temp_paths):
        await make_audio(chunk, voice, temp_path)


def combine_audio_parts(part_paths, final_output_path):
    if len(part_paths) == 1:
        part_paths[0].replace(final_output_path)
        return

    concat_file = TEMP_DIR / f"concat-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.txt"
    lines = []
    for path in part_paths:
        safe_path = str(path.resolve()).replace("'", "'\\''")
        lines.append(f"file '{safe_path}'")
    concat_file.write_text("\n".join(lines), encoding="utf-8")

    cmd = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(final_output_path),
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg is not installed. Run: sudo apt install ffmpeg -y") from exc
    finally:
        if concat_file.exists():
            concat_file.unlink()


def cleanup_temp_files(paths):
    for path in paths:
        try:
            if path.exists():
                path.unlink()
        except Exception:
            pass


async def make_audio_from_text(text, voice, final_output_path, base_title):
    chunks = split_text_into_chunks(text, max_chars=4000)
    if len(chunks) == 1:
        await make_audio(chunks[0], voice, final_output_path)
        return len(chunks)

    temp_paths = [
        TEMP_DIR / f"{safe_slug(base_title)}-part-{index}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}.mp3"
        for index in range(1, len(chunks) + 1)
    ]
    try:
        await make_audio_parts(chunks, voice, temp_paths)
        combine_audio_parts(temp_paths, final_output_path)
        return len(chunks)
    finally:
        cleanup_temp_files(temp_paths)


def save_transcript(title, text):
    transcript_name = make_filename(title).replace(".mp3", ".txt")
    transcript_path = TRANSCRIPT_ARCHIVE_DIR / transcript_name
    transcript_path.write_text(text, encoding="utf-8")
    return str(transcript_path.relative_to(APP_DIR))


def ensure_intro_audio():
    archive_path = ARCHIVE_AUDIO_DIR / WELCOME_FILENAME
    legacy_paths = [
        AUDIO_DIR / WELCOME_FILENAME,
        AUDIO_DIR / "saved" / WELCOME_FILENAME,
    ]
    if not archive_path.exists():
        for legacy_path in legacy_paths:
            if legacy_path.exists():
                shutil.copy2(legacy_path, archive_path)
                break
    if not archive_path.exists():
        try:
            asyncio.run(make_audio(WELCOME_TEXT, "en-US-AndrewNeural", archive_path))
        except Exception:
            # Do not prevent the web service from starting if the external
            # voice engine is temporarily unavailable.
            pass


def get_preview():
    preview = session.get("preview")
    if not preview:
        return None
    filename = safe_filename(preview.get("filename"))
    if not filename or not (ARCHIVE_AUDIO_DIR / filename).exists():
        session.pop("preview", None)
        return None
    return preview


@app.route("/")
def index():
    return render_template(
        "index.html",
        voices=VOICES,
        default_voice=DEFAULT_VOICE,
        selected_voice=get_voice(DEFAULT_VOICE),
        preview=get_preview(),
        message=request.args.get("message"),
    )


@app.route("/create", methods=["POST"])
def create():
    title = request.form.get("title", "").strip() or "Untitled Audio"
    text = request.form.get("text", "").strip()
    voice = request.form.get("voice", DEFAULT_VOICE)

    if voice not in VOICE_BY_ID:
        voice = DEFAULT_VOICE
    voice_info = get_voice(voice)

    if not text:
        return redirect(url_for("index", message="Paste or type some text first."))
    if len(text) > 10000:
        return redirect(url_for("index", message="Keep this version under 10,000 characters."))

    filename = make_filename(title)
    output_path = ARCHIVE_AUDIO_DIR / filename
    transcript_path = save_transcript(title, text)

    try:
        part_count = asyncio.run(make_audio_from_text(text, voice, output_path, title))
    except Exception:
        voice = DEFAULT_VOICE
        voice_info = get_voice(DEFAULT_VOICE)
        try:
            part_count = asyncio.run(make_audio_from_text(text, voice, output_path, title))
        except RuntimeError as exc:
            return redirect(url_for("index", message=str(exc)))
        except Exception:
            return redirect(url_for("index", message="Audio Vault could not create that recording. Try again with the Calm Male Narrator voice."))

    archive_item = {
        "filename": filename,
        "title": clean_display_title(title),
        "voice": voice,
        "voice_label": voice_info["label"],
        "created": datetime.now().strftime("%Y-%m-%d %I:%M %p"),
        "minutes": estimate_minutes(text),
        "transcript": transcript_path,
        "processing_parts": part_count,
        "source": "public_wizard",
    }
    append_archive_item(archive_item)
    session["preview"] = archive_item
    return redirect(url_for("index", result="1"))


@app.route("/start-over", methods=["POST"])
def start_over():
    session.pop("preview", None)
    return redirect(url_for("index"))


@app.route("/preview-audio/<path:filename>")
def preview_audio(filename):
    preview = get_preview()
    filename = safe_filename(filename)
    if not preview or filename != preview.get("filename"):
        abort(404)
    return send_from_directory(ARCHIVE_AUDIO_DIR, filename)


@app.route("/download/<path:filename>")
def download(filename):
    preview = get_preview()
    filename = safe_filename(filename)
    if not preview or filename != preview.get("filename"):
        abort(404)
    return send_from_directory(ARCHIVE_AUDIO_DIR, filename, as_attachment=True)


@app.route("/intro-audio")
def intro_audio():
    ensure_intro_audio()
    return send_from_directory(ARCHIVE_AUDIO_DIR, WELCOME_FILENAME)


@app.route("/voice-sample/<voice_id>")
def voice_sample(voice_id):
    if voice_id not in VOICE_BY_ID:
        abort(404)
    filename = voice_sample_filename(voice_id)
    output_path = VOICE_SAMPLE_DIR / filename
    if not output_path.exists():
        try:
            asyncio.run(make_audio(VOICE_SAMPLE_TEXT, voice_id, output_path))
        except Exception:
            if voice_id == DEFAULT_VOICE:
                abort(500)
            fallback = voice_sample_filename(DEFAULT_VOICE)
            fallback_path = VOICE_SAMPLE_DIR / fallback
            if not fallback_path.exists():
                asyncio.run(make_audio(VOICE_SAMPLE_TEXT, DEFAULT_VOICE, fallback_path))
            return send_from_directory(VOICE_SAMPLE_DIR, fallback)
    return send_from_directory(VOICE_SAMPLE_DIR, filename)


@app.route("/health")
def health():
    return {
        "status": "ok",
        "tool": "DS Digital Designs Audio Vault",
        "archive_count": len(list(ARCHIVE_AUDIO_DIR.glob("*.mp3"))),
    }


ensure_intro_audio()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
