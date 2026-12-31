
/* =========================================
   VEENA AI - COMPLETE FRONTEND JAVASCRIPT
   ========================================= */

let selectedVideoId = null;
let selectedTitle = "";
let selectedChannel = "";
let generatedNotes = [];


/* =========================================
   1. SONG SEARCH
   ========================================= */

async function searchSong() {
    const searchInput = document.getElementById("songSearch");
    const searchResults = document.getElementById("searchResults");
    const status = document.getElementById("status");

    const query = searchInput.value.trim();

    if (!query) {
        status.textContent = "Please enter a song name.";
        searchInput.focus();
        return;
    }

    status.textContent = "Searching YouTube for songs...";
    searchResults.innerHTML = "";

    selectedVideoId = null;
    selectedTitle = "";
    selectedChannel = "";

    hideSongPreview();

    try {
        const response = await fetch(
            `/search?q=${encodeURIComponent(query)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Song search failed.");
        }

        if (!data.results || data.results.length === 0) {
            status.textContent = "No songs found. Try another search.";
            return;
        }

        status.textContent = `Found ${data.results.length} songs. Select one to preview it.`;

        data.results.forEach(song => {
            const card = document.createElement("div");
            card.className = "search-result";

            const thumbnail = document.createElement("img");
            thumbnail.src = song.thumbnail;
            thumbnail.alt = "Song thumbnail";
            thumbnail.loading = "lazy";

            const info = document.createElement("div");
            info.className = "result-info";

            const title = document.createElement("h4");
            title.className = "result-title";
            title.textContent = song.title;

            const channel = document.createElement("p");
            channel.textContent = song.channel;

            const selectText = document.createElement("p");
            selectText.textContent = "Click to select and preview";

            info.appendChild(title);
            info.appendChild(channel);
            info.appendChild(selectText);

            card.appendChild(thumbnail);
            card.appendChild(info);

            card.addEventListener("click", () => {
                selectSong(
                    song.videoId,
                    song.title,
                    song.channel
                );
            });

            searchResults.appendChild(card);
        });

    } catch (error) {
        console.error("Search error:", error);
        status.textContent = error.message;
    }
}


/* =========================================
   2. SELECT SONG
   ========================================= */

function selectSong(videoId, title, channel) {
    selectedVideoId = videoId;
    selectedTitle = title;
    selectedChannel = channel;

    const status = document.getElementById("status");

    status.textContent = `Selected: ${title}`;

    showSongPreview(videoId, title, channel);
}


/* =========================================
   3. YOUTUBE SONG PREVIEW
   ========================================= */

function showSongPreview(videoId, title, channel) {
    const previewSection = document.getElementById("previewSection");
    const youtubePlayer = document.getElementById("youtubePlayer");
    const previewTitle = document.getElementById("previewTitle");
    const previewChannel = document.getElementById("previewChannel");
    const youtubeFallback = document.getElementById("youtubeFallback");

youtubeFallback.href =
    "https://www.youtube.com/watch?v=" + encodeURIComponent(videoId);

    if (!previewSection || !youtubePlayer) {
        console.error("YouTube preview HTML is missing.");
        return;
    }

    previewTitle.textContent = title;
    previewChannel.textContent = channel || "YouTube Preview";

    youtubePlayer.src =
        "https://www.youtube.com/embed/" +
        encodeURIComponent(videoId) +
        "?rel=0";

    previewSection.style.display = "block";

    previewSection.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}


function hideSongPreview() {
    const previewSection = document.getElementById("previewSection");
    const youtubePlayer = document.getElementById("youtubePlayer");

    if (previewSection) {
        previewSection.style.display = "none";
    }

    if (youtubePlayer) {
        youtubePlayer.src = "";
    }
}


/* =========================================
   4. GENERATE NOTATION FROM SELECTED SONG
   ========================================= */

async function generateFromSearch() {
    const status = document.getElementById("status");
    const instrument = document.getElementById("instrument").value;
    const notesContainer = document.getElementById("notes");
    const notationSection = document.getElementById("notation");

    if (!selectedVideoId) {
        status.textContent = "Please search and select a song first.";
        return;
    }

    status.textContent = "Requesting song notation...";
    notesContainer.innerHTML = "";

    try {
        const response = await fetch("/generate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                videoId: selectedVideoId,
                title: selectedTitle,
                instrument: instrument
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Song notation generation failed."
            );
        }

        if (!data.notes || data.notes.length === 0) {
            status.textContent = "No notes were generated.";
            return;
        }

        generatedNotes = data.notes;

        displayNotation(
            data.notes,
            data.title || selectedTitle,
            data.instrument || instrument
        );

        status.textContent = "Notation generated successfully.";

        notationSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {
        console.error("Generation error:", error);
        status.textContent = error.message;
    }
}


/* =========================================
   5. TEST SAMPLE MELODY ENGINE
   ========================================= */

async function testSampleNotation() {
    const instrument = document.getElementById("instrument").value;
    const status = document.getElementById("status");
    const notesContainer = document.getElementById("notes");
    const notationSection = document.getElementById("notation");

    status.textContent = "Analyzing sample audio...";
    notesContainer.innerHTML = "";

    try {
        const response = await fetch("/generate-test", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                instrument: instrument
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Sample notation generation failed."
            );
        }

        if (!data.notes || data.notes.length === 0) {
            status.textContent = "No notes detected in sample audio.";
            return;
        }

        generatedNotes = data.notes;

        displayNotation(
            data.notes,
            data.title || "Melody Engine Test",
            data.instrument || instrument
        );

        status.textContent = "Sample notation generated successfully.";

        notationSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {
        console.error("Sample test error:", error);
        status.textContent = error.message;
    }
}


/* =========================================
   6. DISPLAY SARGAM NOTATION
   ========================================= */

function displayNotation(notes, title, instrument) {
    const notesContainer = document.getElementById("notes");
    const songTitle = document.getElementById("songTitle");
    const instrumentName = document.getElementById("instrumentName");

    notesContainer.innerHTML = "";

    songTitle.textContent = title;

    instrumentName.textContent =
        instrument.charAt(0).toUpperCase() + instrument.slice(1);

    notes.forEach(event => {
        const noteElement = document.createElement("div");
        noteElement.className = "note-event";

        const noteSymbol = document.createElement("div");
        noteSymbol.className = "note-symbol";
        noteSymbol.textContent = event.note;

        const noteTiming = document.createElement("div");
        noteTiming.className = "note-timing";

        const start = Number(event.start || 0).toFixed(2);
        const end = Number(event.end || 0).toFixed(2);

        noteTiming.textContent = `${start}s – ${end}s`;

        const noteDuration = document.createElement("div");
        noteDuration.className = "note-duration";

        const duration = Number(event.duration || 0).toFixed(2);

        noteDuration.textContent = `Duration: ${duration}s`;

        noteElement.appendChild(noteSymbol);
        noteElement.appendChild(noteTiming);
        noteElement.appendChild(noteDuration);

        notesContainer.appendChild(noteElement);
    });
}


/* =========================================
   7. COPY NOTES
   ========================================= */

async function copyNotes() {
    const status = document.getElementById("status");

    if (!generatedNotes || generatedNotes.length === 0) {
        status.textContent = "Generate notation before copying notes.";
        return;
    }

    const noteText = generatedNotes
        .map(event => event.note)
        .join(" ");

    try {
        await navigator.clipboard.writeText(noteText);
        status.textContent = "Sargam notes copied to clipboard!";
    } catch (error) {
        console.error("Clipboard error:", error);

        // Fallback for browsers where Clipboard API is unavailable
        const textArea = document.createElement("textarea");
        textArea.value = noteText;

        document.body.appendChild(textArea);
        textArea.select();

        const copied = document.execCommand("copy");

        document.body.removeChild(textArea);

        status.textContent = copied
            ? "Sargam notes copied to clipboard!"
            : "Unable to copy notes. Please copy them manually.";
    }
}


/* =========================================
   8. DOWNLOAD NOTES AS TXT
   ========================================= */

function downloadNotes() {
    const status = document.getElementById("status");

    if (!generatedNotes || generatedNotes.length === 0) {
        status.textContent = "Generate notation before downloading.";
        return;
    }

    const instrument = document.getElementById("instrument").value;

    const title = selectedTitle || "Melody Engine Test";

    const noteSequence = generatedNotes
        .map(event => event.note)
        .join(" ");

    const timingDetails = generatedNotes
        .map(event => {
            return `${event.note} | Start: ${Number(event.start).toFixed(2)}s | End: ${Number(event.end).toFixed(2)}s | Duration: ${Number(event.duration).toFixed(2)}s`;
        })
        .join("\n");

    const fileContent =
`VEENA AI - SARGAM NOTATION

Song: ${title}
Instrument: ${instrument}

Sargam Notes:
${noteSequence}

Note Timing:
${timingDetails}

Generated using Veena AI.
`;

    const blob = new Blob(
        [fileContent],
        { type: "text/plain;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = "veena_ai_notation.txt";

    document.body.appendChild(link);
    link.click();

    document.body.removeChild(link);
    URL.revokeObjectURL(url);

    status.textContent = "Notation downloaded successfully.";
}


/* =========================================
   9. ENTER KEY SEARCH
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("songSearch");

    if (searchInput) {
        searchInput.addEventListener("keydown", function (event) {
            if (event.key === "Enter") {
                searchSong();
            }
        });
    }
});


async function analyzeAudioFile() {
    const fileInput = document.getElementById("audioFile");
    const status = document.getElementById("uploadStatus");
    const instrument = document.getElementById("instrument").value;

    if (!fileInput.files.length) {
        status.textContent = "Please select an audio file first.";
        return;
    }

    const file = fileInput.files[0];

    if (file.size > 30 * 1024 * 1024) {
        status.textContent = "File is too large. Maximum size is 30 MB.";
        return;
    }

    const formData = new FormData();
    formData.append("audio", file);

    const tonic = document.getElementById("tonic").value;
    formData.append("tonic", tonic);

    status.textContent =
        "Separating vocals and analyzing melody. This may take several minutes...";

    try {
        const response = await fetch("/analyze-audio", {
            method: "POST",
            body: formData
        });

        const responseText = await response.text();

let data;

try {
    data = JSON.parse(responseText);
} catch (error) {
    console.error("Server returned non-JSON:", responseText);

    throw new Error(
        `Server returned HTML or invalid response (HTTP ${response.status}). ` +
        "Check Render logs for the actual error."
    );
}

        if (!response.ok || !data.success) {
            throw new Error(data.error || "Audio analysis failed.");
        }

        generatedNotes = data.notation;

        displayNotation(
            generatedNotes,
            file.name,
            instrument
        );

        status.textContent =
            `Analysis complete! Detected ${generatedNotes.length} note events.`;

        document.getElementById("notation").scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {
        console.error("Audio analysis error:", error);
        status.textContent = error.message;
    }
}

