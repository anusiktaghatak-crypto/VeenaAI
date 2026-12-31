
import librosa
import numpy as np


SARGAM_NOTES = [
    "Sa",
    "Re (Komal)",
    "Re",
    "Ga (Komal)",
    "Ga",
    "Ma",
    "Ma (Tivra)",
    "Pa",
    "Dha (Komal)",
    "Dha",
    "Ni (Komal)",
    "Ni"
]

TONIC_FREQUENCIES = {
    "C": 261.63,
    "C#": 277.18,
    "D": 293.66,
    "D#": 311.13,
    "E": 329.63,
    "F": 349.23,
    "F#": 369.99,
    "G": 392.00,
    "G#": 415.30,
    "A": 440.00,
    "A#": 466.16,
    "B": 493.88
}


def frequency_to_sargam(frequency, tonic="C"):
    if frequency is None or not np.isfinite(frequency) or frequency <= 0:
        return None

    tonic_frequency = TONIC_FREQUENCIES.get(tonic)

    if tonic_frequency is None:
        raise ValueError(f"Unsupported tonic: {tonic}")

    semitones = 12 * np.log2(frequency / tonic_frequency)

    rounded_semitones = int(round(semitones))

    note_index = rounded_semitones % 12
    octave = rounded_semitones // 12

    note_name = SARGAM_NOTES[note_index]

    if octave > 0:
        note_name += "'" * octave

    elif octave < 0:
        note_name += "," * abs(octave)

    return note_name


def fill_short_gaps(notes, max_gap_frames=3):
    result = list(notes)
    i = 0

    while i < len(result):
        if result[i] is not None:
            i += 1
            continue

        start = i

        while i < len(result) and result[i] is None:
            i += 1

        gap_length = i - start

        left_note = result[start - 1] if start > 0 else None
        right_note = result[i] if i < len(result) else None

        if (
            gap_length <= max_gap_frames
            and left_note is not None
            and left_note == right_note
        ):
            for j in range(start, i):
                result[j] = left_note

    return result


def smooth_note_labels(notes, window=5):
    result = list(notes)
    half = window // 2

    for i in range(len(notes)):
        if notes[i] is None:
            continue

        start = max(0, i - half)
        end = min(len(notes), i + half + 1)

        nearby = [
            note for note in notes[start:end]
            if note is not None
        ]

        if not nearby:
            continue

        values, counts = np.unique(
            nearby,
            return_counts=True
        )

        majority = values[int(np.argmax(counts))]

        if counts.max() >= 3 and nearby.count(notes[i]) <= 1:
            result[i] = majority

    return result


def extract_sargam(
    audio_path,
    tonic="C",
    min_duration=0.12,
    probability_threshold=0.65
):

    if tonic not in TONIC_FREQUENCIES:
        raise ValueError(f"Unsupported tonic: {tonic}")

    audio, sample_rate = librosa.load(
        audio_path,
        sr=22050,
        mono=True
    )

    if len(audio) == 0:
        raise ValueError("Audio file is empty.")

    audio = librosa.util.normalize(audio)

    hop_length = 256
    frame_length = 2048

    pitches, voiced_flags, probabilities = librosa.pyin(
        audio,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=sample_rate,
        frame_length=frame_length,
        hop_length=hop_length
    )

    frame_times = librosa.frames_to_time(
        np.arange(len(pitches)),
        sr=sample_rate,
        hop_length=hop_length
    )

    labels = []

    for pitch, voiced, probability in zip(
        pitches,
        voiced_flags,
        probabilities
    ):

        if (
            not voiced
            or np.isnan(pitch)
            or np.isnan(probability)
            or probability < probability_threshold
        ):
            labels.append(None)

        else:
            labels.append(
                frequency_to_sargam(pitch, tonic)
            )

    labels = smooth_note_labels(
        labels,
        window=5
    )

    labels = fill_short_gaps(
        labels,
        max_gap_frames=3
    )

    events = []

    current_note = None
    start_frame = 0

    for i, note in enumerate(labels):

        if note == current_note:
            continue

        if current_note is not None:

            start_time = float(frame_times[start_frame])
            end_time = float(frame_times[i])

            duration = end_time - start_time

            if duration >= min_duration:

                events.append({
                    "note": current_note,
                    "start": round(start_time, 2),
                    "end": round(end_time, 2),
                    "duration": round(duration, 2)
                })

        current_note = note
        start_frame = i

    if current_note is not None:

        start_time = float(frame_times[start_frame])
        end_time = len(audio) / sample_rate

        duration = end_time - start_time

        if duration >= min_duration:

            events.append({
                "note": current_note,
                "start": round(start_time, 2),
                "end": round(end_time, 2),
                "duration": round(duration, 2)
            })

    if not events:
        raise ValueError(
            "No clear melody detected. Try cleaner audio."
        )

    return events
