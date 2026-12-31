
import os
import uuid
from pathlib import Path

import requests
from flask import Flask, render_template, request, jsonify
import soundfile as sf

from melody import extract_sargam


app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"

UPLOAD_FOLDER.mkdir(exist_ok=True)

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

ALLOWED_EXTENSIONS = {"wav", "mp3", "flac", "ogg"}

MAX_AUDIO_DURATION = 300


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()

    if not query:
        return jsonify({
            "success": False,
            "error": "Please enter a song name."
        }), 400

    if not YOUTUBE_API_KEY:
        return jsonify({
            "success": False,
            "error": "YouTube API key is missing."
        }), 500

    url = "https://www.googleapis.com/youtube/v3/search"

    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": 10,
        "key": YOUTUBE_API_KEY,
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=20
        )

        response.raise_for_status()

        data = response.json()
        results = []

        for item in data.get("items", []):
            snippet = item.get("snippet", {})
            video_id = item.get("id", {}).get("videoId")

            thumbnails = snippet.get("thumbnails", {})

            thumbnail = (
                thumbnails.get("high", {}).get("url")
                or thumbnails.get("default", {}).get("url")
            )

            if video_id:
                results.append({
                    "videoId": video_id,
                    "title": snippet.get("title", "Untitled video"),
                    "channel": snippet.get("channelTitle", "Unknown channel"),
                    "thumbnail": thumbnail,
                })

        return jsonify({
            "success": True,
            "results": results
        })

    except requests.RequestException as e:
        print("YouTube search error:", str(e), flush=True)

        return jsonify({
            "success": False,
            "error": "YouTube search failed."
        }), 500


@app.route("/generate", methods=["POST"])
def generate():
    return jsonify({
        "success": False,
        "error": "Please upload an audio file for Sargam analysis."
    }), 501


@app.route("/generate-test", methods=["POST"])
def generate_test():
    test_audio = UPLOAD_FOLDER / "test_song.wav"

    if not test_audio.exists():
        return jsonify({
            "success": False,
            "error": "uploads/test_song.wav was not found."
        }), 404

    try:
        tonic = (
            request.json.get("tonic", "C")
            if request.is_json
            else "C"
        )

        notation = extract_sargam(
            str(test_audio),
            tonic=tonic
        )

        return jsonify({
            "success": True,
            "notation": notation
        })

    except Exception as e:
        print("Test melody error:", repr(e), flush=True)

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/analyze-audio", methods=["POST"])
def analyze_audio():

    if "audio" not in request.files:
        return jsonify({
            "success": False,
            "error": "No audio file uploaded."
        }), 400

    file = request.files["audio"]

    if not file.filename:
        return jsonify({
            "success": False,
            "error": "Please select an audio file."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "error": "Upload WAV, MP3, FLAC, or OGG audio."
        }), 400

    extension = file.filename.rsplit(".", 1)[1].lower()

    audio_path = UPLOAD_FOLDER / (
        f"{uuid.uuid4().hex}.{extension}"
    )

    try:
        file.save(str(audio_path))

        print("Audio uploaded successfully.", flush=True)

        audio_info = sf.info(str(audio_path))
        duration = audio_info.duration

        print(f"Audio duration: {duration:.2f} seconds", flush=True)

        if duration > MAX_AUDIO_DURATION:
            return jsonify({
                "success": False,
                "error": "Audio must be 5 minutes or shorter."
            }), 400

        if duration < 1:
            return jsonify({
                "success": False,
                "error": "Audio is too short."
            }), 400

        tonic = request.form.get("tonic", "C").strip()

        print(f"Selected tonic: {tonic}", flush=True)
        print("Starting direct pitch analysis...", flush=True)

        # Analyze audio directly without Demucs vocal separation.
        notation = extract_sargam(
            str(audio_path),
            tonic=tonic
        )

        print("Pitch analysis completed.", flush=True)

        if not notation:
            return jsonify({
                "success": False,
                "error": "No melody detected. Try a clearer audio clip."
            }), 422

        return jsonify({
            "success": True,
            "message": "Audio analysis completed.",
            "notation": notation
        })

    except Exception as e:
        print("Audio analysis error:", repr(e), flush=True)

        return jsonify({
            "success": False,
            "error": "Audio analysis failed. Check Render logs."
        }), 500

    finally:
        if audio_path.exists():
            try:
                audio_path.unlink()
            except OSError:
                pass


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "success": False,
        "error": "File too large. Maximum upload size is 30 MB."
    }), 413


if __name__ == "__main__":
    app.run(
        debug=False,
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000))
    )
