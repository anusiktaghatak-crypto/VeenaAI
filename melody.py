
import numpy as np
import soundfile as sf


SARGAM_NOTES = [
    "Sa", "Re (Komal)", "Re", "Ga (Komal)",
    "Ga", "Ma", "Ma (Tivra)", "Pa",
    "Dha (Komal)", "Dha", "Ni (Komal)", "Ni"
]

TONIC_FREQUENCIES = {
    "C": 261.63, "C#": 277.18, "D": 293.66,
    "D#": 311.13, "E": 329.63, "F": 349.23,
    "F#": 369.99, "G": 392.00, "G#": 415.30,
    "A": 440.00, "A#": 466.16, "B": 493.88
}

SAMPLE_RATE = 22050
FRAME_LENGTH = 4096
HOP_LENGTH = 512


def frequency_to_sargam(frequency, tonic="C"):
    if frequency is None or not np.isfinite(frequency) or frequency <= 0:
        return None

    tonic_frequency = TONIC_FREQUENCIES.get(tonic)

    if tonic_frequency is None:
        raise ValueError(f"Unsupported tonic: {tonic}")

    semitones = 12 * np.log2(frequency / tonic_frequency)
    rounded = int(round(semitones))

    note = SARGAM_NOTES[rounded % 12]
    octave = rounded // 12

    if octave > 0:
        note += "'" * octave
    elif octave < 0:
        note += "," * abs(octave)

    return note


def load_audio(audio_path):
    audio, sr = sf.read(
        audio_path,
        dtype="float32",
        always_2d=True
    )

    if audio.size == 0:
        raise ValueError("Audio file is empty.")

    audio = np.mean(audio, axis=1)

    if sr != SAMPLE_RATE:
        old_times = np.arange(len(audio)) / sr
        new_length = int(len(audio) * SAMPLE_RATE / sr)
        new_times = np.arange(new_length) / SAMPLE_RATE

        audio = np.interp(
            new_times, old_times, audio
        ).astype(np.float32)

    if not np.all(np.isfinite(audio)):
        raise ValueError("Audio contains invalid values.")

    return audio


def detect_pitch(frame):
    rms = np.sqrt(np.mean(frame * frame))

    if rms < 0.008:
        return None

    windowed = frame * np.hanning(len(frame))
    spectrum = np.abs(np.fft.rfft(windowed))

    frequencies = (
        np.arange(len(spectrum)) * SAMPLE_RATE / len(frame)
    )

    # Search for fundamental frequencies between 75 and 850 Hz.
    valid = np.where(
        (frequencies >= 75) & (frequencies <= 850)
    )[0]

    peaks = valid[
        (spectrum[valid] > spectrum[valid - 1]) &
        (spectrum[valid] >= spectrum[valid + 1])
    ]

    if len(peaks) == 0:
        return None

    best_frequency = None
    best_score = -1

    # Harmonic scoring helps favour a fundamental over an overtone.
    for peak in peaks:
        candidate = frequencies[peak]
        score = 0.0

        for harmonic in range(1, 6):
            target = candidate * harmonic

            if target >= SAMPLE_RATE / 2:
                break

            index = int(round(
                target * len(frame) / SAMPLE_RATE
            ))

            if index < len(spectrum):
                score += spectrum[index] / np.sqrt(harmonic)

        if score > best_score:
            best_score = score
            best_frequency = candidate

    if best_frequency is None:
        return None

    return float(best_frequency)


def smooth_pitch_values(pitches):
    result = list(pitches)

    for i in range(1, len(pitches) - 1):
        previous = pitches[i - 1]
        current = pitches[i]
        following = pitches[i + 1]

        if previous is None or current is None or following is None:
            continue

        # Remove isolated octave errors.
        if (
            abs(current - previous) > 11.5
            and abs(current - following) > 11.5
            and abs(previous - following) < 1.5
        ):
            result[i] = previous

    return result


def fill_short_gaps(notes, max_gap=2):
    result = list(notes)
    i = 0

    while i < len(result):
        if result[i] is not None:
            i += 1
            continue

        start = i

        while i < len(result) and result[i] is None:
            i += 1

        left = result[start - 1] if start > 0 else None
        right = result[i] if i < len(result) else None

        if (
            i - start <= max_gap
            and left is not None
            and left == right
        ):
            for j in range(start, i):
                result[j] = left

    return result


def remove_short_events(events, min_duration):
    if len(events) < 2:
        return events

    cleaned = []

    for event in events:
        if event["duration"] >= min_duration:
            cleaned.append(event)

        elif cleaned:
            previous = cleaned[-1]

            # Join a tiny fragment into the preceding note.
            if previous["note"] == event["note"]:
                previous["end"] = event["end"]
                previous["duration"] = round(
                    previous["end"] - previous["start"], 2
                )

    return cleaned


def extract_sargam(
    audio_path,
    tonic="C",
    min_duration=0.16,
    probability_threshold=0.65
):
    if tonic not in TONIC_FREQUENCIES:
        raise ValueError(f"Unsupported tonic: {tonic}")

    audio = load_audio(audio_path)

    if len(audio) < FRAME_LENGTH:
        raise ValueError("Audio is too short for analysis.")

    pitches = []
    times = []

    for start in range(
        0,
        len(audio) - FRAME_LENGTH + 1,
        HOP_LENGTH
    ):
        frame = audio[start:start + FRAME_LENGTH]

        pitches.append(detect_pitch(frame))
        times.append(
            (start + FRAME_LENGTH / 2) / SAMPLE_RATE
        )

    pitches = smooth_pitch_values(pitches)

    labels = [
        frequency_to_sargam(pitch, tonic)
        if pitch is not None else None
        for pitch in pitches
    ]

    labels = fill_short_gaps(labels)

    events = []
    current_note = labels[0]
    start_frame = 0

    for i in range(1, len(labels)):
        if labels[i] == current_note:
            continue

        if current_note is not None:
            start_time = times[start_frame]
            end_time = times[i - 1] + HOP_LENGTH / SAMPLE_RATE

            duration = end_time - start_time

            events.append({
                "note": current_note,
                "start": round(start_time, 2),
                "end": round(end_time, 2),
                "duration": round(duration, 2)
            })

        current_note = labels[i]
        start_frame = i

    if current_note is not None:
        start_time = times[start_frame]
        end_time = times[-1] + HOP_LENGTH / SAMPLE_RATE

        events.append({
            "note": current_note,
            "start": round(start_time, 2),
            "end": round(end_time, 2),
            "duration": round(end_time - start_time, 2)
        })

    events = remove_short_events(events, min_duration)

    if not events:
        raise ValueError("No clear melody detected.")

    return events
