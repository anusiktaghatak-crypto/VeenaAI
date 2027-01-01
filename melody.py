
import numpy as np
import soundfile as sf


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

    rounded = int(round(semitones))
    note_index = rounded % 12
    octave = rounded // 12

    note = SARGAM_NOTES[note_index]

    if octave > 0:
        note += "'" * octave
    elif octave < 0:
        note += "," * abs(octave)

    return note


def load_audio(audio_path, target_sr=22050):
    audio, sample_rate = sf.read(
        audio_path,
        dtype="float32",
        always_2d=True
    )

    if audio.size == 0:
        raise ValueError("Audio file is empty.")

    # Convert stereo to mono.
    audio = np.mean(audio, axis=1)

    # Resample without librosa.
    if sample_rate != target_sr:
        old_times = np.arange(len(audio)) / sample_rate
        new_length = int(len(audio) * target_sr / sample_rate)
        new_times = np.arange(new_length) / target_sr

        audio = np.interp(
            new_times,
            old_times,
            audio
        ).astype(np.float32)

    if not np.all(np.isfinite(audio)):
        raise ValueError("Audio contains invalid values.")

    return audio, target_sr


def detect_pitch(frame, sample_rate):
    # Ignore very quiet frames.
    rms = np.sqrt(np.mean(frame * frame))

    if rms < 0.008:
        return None

    window = np.hanning(len(frame))
    spectrum = np.abs(np.fft.rfft(frame * window))

    if len(spectrum) < 10:
        return None

    frequencies = (
        np.arange(len(spectrum)) * sample_rate / len(frame)
    )

    # Restrict the fundamental frequency search.
    valid = np.where(
        (frequencies >= 65) &
        (frequencies <= 1000)
    )[0]

    if len(valid) == 0:
        return None

    # Find local spectral peaks.
    peaks = valid[
        (spectrum[valid] > spectrum[valid - 1]) &
        (spectrum[valid] >= spectrum[valid + 1])
    ]

    if len(peaks) == 0:
        return None

    best_frequency = None
    best_score = 0.0

    # Score candidates using their harmonic strengths.
    for peak in peaks:
        candidate = frequencies[peak]

        if candidate <= 0:
            continue

        score = 0.0

        for harmonic in range(1, 6):
            target_frequency = candidate * harmonic

            if target_frequency >= sample_rate / 2:
                break

            target_bin = int(round(
                target_frequency * len(frame) / sample_rate
            ))

            if target_bin < len(spectrum):
                score += spectrum[target_bin] / np.sqrt(harmonic)

        if score > best_score:
            best_score = score
            best_frequency = candidate

    if best_frequency is None:
        return None

    # Refine the frequency using neighbouring FFT bins.
    peak_bin = int(round(
        best_frequency * len(frame) / sample_rate
    ))

    if 1 <= peak_bin < len(spectrum) - 1:
        left = spectrum[peak_bin - 1]
        middle = spectrum[peak_bin]
        right = spectrum[peak_bin + 1]

        denominator = left - 2 * middle + right

        if abs(denominator) > 1e-10:
            adjustment = 0.5 * (left - right) / denominator
            adjustment = np.clip(adjustment, -1, 1)

            best_frequency = (
                peak_bin + adjustment
            ) * sample_rate / len(frame)

    return float(best_frequency)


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

        if nearby:
            values, counts = np.unique(
                nearby,
                return_counts=True
            )

            majority = values[np.argmax(counts)]

            if counts.max() >= 3 and nearby.count(notes[i]) <= 1:
                result[i] = majority

    return result


def fill_short_gaps(notes, max_gap_frames=2):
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

        left = result[start - 1] if start > 0 else None
        right = result[i] if i < len(result) else None

        if (
            gap_length <= max_gap_frames
            and left is not None
            and left == right
        ):
            for j in range(start, i):
                result[j] = left

    return result


def extract_sargam(
    audio_path,
    tonic="C",
    min_duration=0.12,
    probability_threshold=0.65
):
    if tonic not in TONIC_FREQUENCIES:
        raise ValueError(f"Unsupported tonic: {tonic}")

    audio, sample_rate = load_audio(audio_path)

    if len(audio) == 0:
        raise ValueError("Audio file is empty.")

    # Small, independent frames keep memory usage low.
    frame_length = 4096
    hop_length = 512

    labels = []
    frame_times = []

    for start in range(0, len(audio) - frame_length + 1, hop_length):
        frame = audio[start:start + frame_length]

        pitch = detect_pitch(frame, sample_rate)

        if pitch is None:
            labels.append(None)
        else:
            labels.append(
                frequency_to_sargam(pitch, tonic)
            )

        frame_times.append(
            (start + frame_length / 2) / sample_rate
        )

    if not labels:
        raise ValueError(
            "Audio is too short for pitch analysis."
        )

    labels = smooth_note_labels(labels, window=5)
    labels = fill_short_gaps(labels, max_gap_frames=2)

    events = []

    current_note = labels[0]
    start_frame = 0

    for i in range(1, len(labels)):
        note = labels[i]

        if note == current_note:
            continue

        if current_note is not None:
            start_time = frame_times[start_frame]
            end_time = frame_times[i - 1] + hop_length / sample_rate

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
        start_time = frame_times[start_frame]
        end_time = frame_times[-1] + hop_length / sample_rate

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
