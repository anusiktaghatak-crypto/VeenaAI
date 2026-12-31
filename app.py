import os
import sys
import uuid
import shutil
import subprocess
from pathlib import Path

import requests
import soundfile as sf
from flask import Flask, render_template, request, jsonify

from melody import extract_sargam


app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
SEPARATED_FOLDER = BASE_DIR / "separated"

UPLOAD_FOLDER.mkdir(exist_ok=True)
SEPARATED_FOLDER.mkdir(exist_ok=True)

app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

ALLOWED_EXTENSIONS = {"wav", "mp3", "flac", "ogg"}

MAX_AUDIO_DURATION = 300


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def separate_vocals(audio_path):
    audio_path = Path(audio_path).resolve()

    if not audio_path.exists():
        raise FileNotFoundError("Uploaded audio file not found.")

    output_folder = SEPARATED_FOLDER / uuid.uuid4().hex
    output_folder.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "demucs",
        "--two-stems=vocals",
        "-n",
        "htdemucs",
        "-d",
        "cpu",
        "-o",
        str(output_folder),
        str(audio_path),
    ]

    print("Starting Demucs vocal separation...")

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=900,
    )

    if result.returncode != 0:
        error_text = (
            result.stderr[-3000:]
            if result.stderr
            else "Unknown Demucs error."
        )

        raise RuntimeError(f"Demucs failed:\n{error_text}")

    vocals_path = (
        output_folder
        / "htdemucs"
        / audio_path.stem
        / "vocals.wav"
    )

    if not vocals_path.exists():
        raise FileNotFoundError(
            "Demucs completed but vocals.wav was not found."
        )

    return vocals_path, output_folder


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
                    "title": snippet.get(
                        "title",
                        "Untitled video"
                    ),
                    "channel": snippet.get(
                        "channelTitle",
                        "Unknown channel"
                    ),
                    "thumbnail": thumbnail,
                })

        return jsonify({
            "success": True,
            "results": results
        })

    except requests.RequestException as e:
        print("YouTube search error:", str(e))

        return jsonify({
            "success": False,
            "error": "YouTube search failed. Please try again later."
        }), 500


@app.route("/generate", methods=["POST"])
def generate():
    return jsonify({
        "success": False,
        "error": (
            "Automatic YouTube audio transcription is not connected yet. "
            "Please upload an audio file using Analyze Audio."
        )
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
        print("Test melody error:", str(e))

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/analyze-audio", methods=["POST"])
def analyze_audio():

    if "audio" not in request.files:
        return jsonify({
            "success": False,
            "error": "No audio file was uploaded."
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
            "error": "Unsupported format. Upload WAV, MP3, FLAC, or OGG."
        }), 400

    extension = file.filename.rsplit(".", 1)[1].lower()

    original_path = UPLOAD_FOLDER / (
        f"{uuid.uuid4().hex}.{extension}"
    )

    separation_folder = None

    try:
        file.save(str(original_path))

        print("Audio uploaded successfully.")

        try:
            duration = sf.info(
                str(original_path)
            ).duration

        except Exception as audio_error:
            raise ValueError(
                "Could not read this audio file. "
                "Try converting it to WAV or MP3."
            ) from audio_error

        if duration > MAX_AUDIO_DURATION:
            return jsonify({
                "success": False,
                "error": (
                    "Audio is too long. "
                    "Please upload a clip under 2 minutes."
                )
            }), 400

        if duration < 1:
            return jsonify({
                "success": False,
                "error": (
                    "Audio is too short. "
                    "Please upload at least 1 second."
                )
            }), 400

        tonic = request.form.get(
            "tonic",
            "C"
        ).strip()

        print(f"Audio duration: {duration:.2f} seconds")
        print(f"Selected tonic: {tonic}")
        print("Separating vocals...")

        vocals_path, separation_folder = separate_vocals(
            original_path
        )

        print("Analyzing separated vocals...")

        notation = extract_sargam(
            str(vocals_path),
            tonic=tonic
        )

        return jsonify({
            "success": True,
            "message": "Vocal analysis completed.",
            "notation": notation
        })

    except subprocess.TimeoutExpired:
        return jsonify({
            "success": False,
            "error": (
                "Vocal separation timed out. "
                "Try a shorter audio file."
            )
        }), 500

    except ValueError as e:
        print("AUDIO VALIDATION ERROR:", repr(e), flush=True)

        return jsonify({
        "success": False,
        "error": str(e)
    }), 400

    except Exception as e:
        print("Audio analysis error:", str(e))

        return jsonify({
            "success": False,
            "error": (
                "Audio analysis failed. "
                "Check the Flask terminal for details."
            )
        }), 500

    finally:
        if original_path.exists():
            try:
                original_path.unlink()

            except OSError as e:
                print("Could not remove uploaded audio:", e)

        if separation_folder and separation_folder.exists():
            try:
                shutil.rmtree(separation_folder)

            except OSError as e:
                print("Could not remove Demucs output:", e)


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "success": False,
        "error": "File is too large. Maximum upload size is 30 MB."
    }), 413


if __name__ == "__main__":
    app.run(
        debug=False,
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000))
    )