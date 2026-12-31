
import subprocess
import sys
import os
from pathlib import Path


def separate_vocals(audio_path):
    """
    Separate vocals from a music file using Demucs.

    Returns:
        Path to the extracted vocals WAV file.
    """

    audio_path = Path(audio_path).resolve()

    if not audio_path.exists():
        raise FileNotFoundError(
            f"Audio file not found: {audio_path}"
        )

    output_folder = Path("separated").resolve()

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
        str(audio_path)
    ]

    print("Starting AI vocal separation...")
    print("This may take several minutes.")

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Demucs failed:\n" + result.stderr
        )

    track_folder = (
        output_folder
        / "htdemucs"
        / audio_path.stem
    )

    vocals_path = track_folder / "vocals.wav"

    if not vocals_path.exists():
        raise FileNotFoundError(
            f"Vocals file was not generated: {vocals_path}"
        )

    print("Vocal separation complete!")
    print(f"Vocals saved to: {vocals_path}")

    return vocals_path


if __name__ == "__main__":

    test_audio = input(
        "Enter the path of your song audio file: "
    ).strip().strip('"')

    try:
        vocals = separate_vocals(test_audio)

        print("\nSuccessfully extracted vocals:")
        print(vocals)

    except Exception as e:
        print("\nERROR:")
        print(e)
