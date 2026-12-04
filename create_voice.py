#!/usr/bin/env python3
"""
create_voice.py - turn text into spoken audio with Python.

Picks the best available text-to-speech engine automatically:

    edge-tts   best quality, many voices, needs internet   pip install edge-tts
    gTTS       simple, needs internet                      pip install gTTS
    pyttsx3    fully offline, robotic, system voices       pip install pyttsx3

Quick start:
    pip install edge-tts
    python create_voice.py --text "Hello from Python!" --out hello.mp3
    python create_voice.py --text "Hello!" --voice en-GB-SoniaNeural
    python create_voice.py --list-voices
    python create_voice.py --file script.txt --out narration.mp3
    cat script.txt | python create_voice.py --out narration.mp3

On Linux, pyttsx3 also needs a speech backend:
    sudo apt install espeak-ng

Note: this makes a *synthetic voice* (text-to-speech). It is not voice
cloning, which needs a model trained on a sample of a real person's voice.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

ENGINES = ("edge", "gtts", "pyttsx3")
MODULES = {"edge": "edge_tts", "gtts": "gtts", "pyttsx3": "pyttsx3"}
INSTALL = {
    "edge": "pip install edge-tts",
    "gtts": "pip install gTTS",
    "pyttsx3": "pip install pyttsx3",
}
# pyttsx3 writes WAV; the online engines write MP3.
EXTENSION = {"edge": ".mp3", "gtts": ".mp3", "pyttsx3": ".wav"}

DEFAULT_EDGE_VOICE = "en-US-AriaNeural"
SAMPLE_TEXT = "Hello! This voice was created with Python."


def installed(engine: str) -> bool:
    return importlib.util.find_spec(MODULES[engine]) is not None


def pick_engine(requested: str) -> str:
    if requested != "auto":
        return requested
    for engine in ENGINES:
        if installed(engine):
            return engine
    sys.exit(
        "No text-to-speech engine found.\n"
        "Install at least one of these:\n"
        "  pip install edge-tts   (best quality, needs internet)\n"
        "  pip install gTTS       (simple, needs internet)\n"
        "  pip install pyttsx3    (offline)"
    )


def resolve_out(out: str | None, engine: str) -> Path:
    ext = EXTENSION[engine]
    path = Path(out).expanduser() if out else Path("voice" + ext)
    if path.suffix.lower() != ext:
        print(f"Note: {engine} produces {ext} audio, saving to {path.with_suffix(ext)}")
        path = path.with_suffix(ext)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_text(args: argparse.Namespace) -> str | None:
    if args.text is not None:
        return args.text
    if args.file is not None:
        return Path(args.file).expanduser().read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return None


# --------------------------------------------------------------------------- #
# Engines
# --------------------------------------------------------------------------- #
async def _edge_save(text: str, out: Path, voice: str, rate: int, volume: int) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(
        text,
        voice,
        rate=f"{rate:+d}%",
        volume=f"{volume:+d}%",
    )
    await communicate.save(str(out))


def speak_edge(text: str, out: Path, args: argparse.Namespace) -> None:
    rate = max(-100, min(100, args.rate if args.rate is not None else 0))
    volume = max(-100, min(100, args.volume if args.volume is not None else 0))
    voice = args.voice or DEFAULT_EDGE_VOICE
    asyncio.run(_edge_save(text, out, voice, rate, volume))


def speak_gtts(text: str, out: Path, args: argparse.Namespace) -> None:
    from gtts import gTTS

    gTTS(text=text, lang=args.lang, slow=args.slow).save(str(out))


def speak_pyttsx3(text: str, out: Path, args: argparse.Namespace) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    if args.voice:
        engine.setProperty("voice", args.voice)
    if args.rate is not None:
        engine.setProperty("rate", args.rate)  # words per minute
    if args.volume is not None:
        engine.setProperty("volume", max(0, min(100, args.volume)) / 100)

    engine.save_to_file(text, str(out))
    engine.runAndWait()


def synthesize(text: str, out: Path, engine: str, args: argparse.Namespace) -> None:
    if engine == "edge":
        speak_edge(text, out, args)
    elif engine == "gtts":
        speak_gtts(text, out, args)
    else:
        speak_pyttsx3(text, out, args)


# --------------------------------------------------------------------------- #
# Voice listing
# --------------------------------------------------------------------------- #
def list_voices(engine: str, lang: str) -> None:
    if engine == "edge":
        import edge_tts

        voices = asyncio.run(edge_tts.list_voices())
        rows = [v for v in voices if v["Locale"].lower().startswith(lang.lower())]
        rows.sort(key=lambda v: (v["Locale"], v["ShortName"]))
        for v in rows:
            print(f'{v["ShortName"]:<32} {v["Gender"]:<7} {v["Locale"]}')
        print(f"\n{len(rows)} voices. Use one with: --voice <ShortName>")

    elif engine == "gtts":
        from gtts.lang import tts_langs

        langs = tts_langs()
        for code, name in sorted(langs.items()):
            print(f"{code:<8} {name}")
        print("\nUse one with: --lang <code>")

    else:
        import pyttsx3

        engine_obj = pyttsx3.init()
        for v in engine_obj.getProperty("voices"):
            print(f"{v.id:<40} {v.name}")
        print("\nUse one with: --voice <id>")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create spoken audio from text.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            '  python create_voice.py --text "Hello!" --out hello.mp3\n'
            "  python create_voice.py --list-voices --lang en\n"
            "  python create_voice.py --file script.txt --voice en-GB-SoniaNeural\n"
        ),
    )
    parser.add_argument("-t", "--text", help="text to speak")
    parser.add_argument("-f", "--file", help="read text from a file (UTF-8)")
    parser.add_argument("-o", "--out", help="output file (default: voice.<ext>)")
    print('h')
    parser.add_argument(
        "-e",
        "--engine",
        choices=("auto",) + ENGINES,
        default="auto",
        help="TTS engine (default: first one installed)",
    )
    parser.add_argument("-v", "--voice", help="voice name or id for the engine")
    parser.add_argument("-l", "--lang", default="en", help="language code (gTTS, default: en)")
    parser.add_argument(
        "-r",
        "--rate",
        type=int,
        help="speed: percent change for edge (-100..100), words/min for pyttsx3",
    )
    parser.add_argument(
        "-V",
        "--volume",
        type=int,
        help="volume percent 0..100 (edge, pyttsx3)",
    )
    parser.add_argument("--slow", action="store_true", help="slow speech (gTTS)")
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="list available voices and exit",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    engine = pick_engine(args.engine)

    if args.list_voices:
        list_voices(engine, args.lang)
        return 0

    text = load_text(args)
    if text is None:
        print(f"No text given; using the sample: {SAMPLE_TEXT!r}")
        text = SAMPLE_TEXT
    text = text.strip()
    if not text:
        sys.exit("Nothing to say: the input text is empty.")

    try:
        out = resolve_out(args.out, engine)
        synthesize(text, out, engine, args)
    except ModuleNotFoundError:
        sys.exit(f"'{MODULES[engine]}' is not installed. Run: {INSTALL[engine]}")
    except Exception as exc:  # noqa: BLE001 - surface a friendly CLI error
        hint = ""
        if engine == "pyttsx3" and sys.platform.startswith("linux"):
            hint = "\nHint: pyttsx3 needs a backend, try: sudo apt install espeak-ng"
        sys.exit(f"{engine} failed: {exc}{hint}")

    size = out.stat().st_size
    print(f"Saved {out} ({size:,} bytes) using {engine}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
