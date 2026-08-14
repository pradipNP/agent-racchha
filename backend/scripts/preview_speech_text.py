"""Manual helper for reviewing TTS pronunciation text (not used by pytest).

Print speech-normalized text for sample sentences. Pass --speak to hear Hemant once.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.speech.speech_text_normalizer import prepare_speech_text  # noqa: E402

DEFAULT_SAMPLES: tuple[str, ...] = (
    "Bilkul Gurubhai, abhi Notepad khol raha hoon!",
    "hello Gurubhai kya haal hai",
    "Racchha Gurubhai, Chrome kholo aur YouTube search karo.",
    "Python kya hota hai?",
    "Racchha AI, aaj hum apna computer control system bana rahe hain.",
    "Open Chrome and search Google.",
    "https://google.com",
    r"D:\Web_Projects\Racchha\backend",
    "Python 3.12 Windows 11 par chal raha hai.",
    "बिल्कुल गुरुभाई, अभी नोटपैड खोल रहा हूँ।",
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Preview speech-only TTS text.")
    parser.add_argument(
        "sentences",
        nargs="*",
        help="Sentences to normalize (defaults to built-in Racchha samples).",
    )
    parser.add_argument(
        "--speak",
        action="store_true",
        help="Play each speech sentence through the production TTS pipeline.",
    )
    args = parser.parse_args()

    sentences = args.sentences or list(DEFAULT_SAMPLES)
    speech_lines: list[str] = []

    for original in sentences:
        speech = prepare_speech_text(original)
        speech_lines.append(speech)
        print(f"ORIGINAL: {original}")
        print(f"SPEECH:   {speech}")
        print()

    if args.speak:
        from app.dependencies import get_tts_synthesizer

        synthesizer = get_tts_synthesizer()
        for speech in speech_lines:
            if speech.strip():
                synthesizer.speak(speech)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
