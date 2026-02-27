from __future__ import annotations

import subprocess
from pathlib import Path


AUDIO_DIR = Path("P:/Coding/Fruit Frenzy Saga/assets/audio")


def convert_audio() -> None:
    if not AUDIO_DIR.exists():
        print("Audio directory not found.")
        return

    print("Scanning for .m4a files to convert...")

    for m4a_path in AUDIO_DIR.iterdir():
        if not m4a_path.is_file():
            continue

        if m4a_path.suffix.lower() != ".m4a":
            continue

        wav_path = m4a_path.with_suffix(".wav")

        print(f"Converting: {m4a_path.name} -> {wav_path.name}")

        try:
            # ffmpeg -y = overwrite output if exists
            result = subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i", str(m4a_path),
                    str(wav_path),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )

            if wav_path.exists():
                print(f"Success. Removing original {m4a_path.name}")
                m4a_path.unlink()
            else:
                print(f"Error: wav file not created for {m4a_path.name}")

        except subprocess.CalledProcessError:
            print(f"FFmpeg failed to convert {m4a_path.name}")
        except FileNotFoundError:
            print("FFmpeg not found. Please install FFmpeg and add it to PATH.")
            return


if __name__ == "__main__":
    convert_audio()