
from melody import extract_sargam

audio_path = "uploads/test_song.wav"

print("Analyzing audio...")
print()

events = extract_sargam(
    audio_path,
    tonic="C"
)

print("Detected Melody:")
print()

for event in events:

    print(
        f"{event['note']:15} | "
        f"{event['start']:5.2f}s - "
        f"{event['end']:5.2f}s | "
        f"Duration: {event['duration']:.2f}s"
    )

print()
print("Sargam Sequence:")
print()

print(
    " ".join(
        event["note"]
        for event in events
    )
)
