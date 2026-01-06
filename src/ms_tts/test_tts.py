import queue
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Optional, Tuple

import grpc

from ms_tts.protos import tts_pb2, tts_pb2_grpc


def start_wav_recorder(output_path: Path) -> subprocess.Popen:
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",  # autodetect input format
            "-acodec",
            "pcm_s16le",
            "-ar",
            "48000",
            "-ac",
            "1",
            str(output_path),
        ],
        stdin=subprocess.PIPE,
    )

    assert proc.stdin is not None
    return proc


def audio_worker(
    audio_sink,
    stub,
    text_queue: queue.Queue[Optional[Tuple[int, str]]],
    session_dir: Path,
):
    try:
        while True:
            item = text_queue.get()
            if item is None:
                break

            index, text = item
            wav_path = session_dir / f"{index}.wav"

            request = tts_pb2.TTSRequest(text=text)
            wav_proc = start_wav_recorder(wav_path)
            assert wav_proc.stdin is not None

            for chunk in stub.TTS(request):
                if chunk.audio_opus:
                    # live playback
                    audio_sink.write(chunk.audio_opus)
                    audio_sink.flush()

                    # save to wav
                    wav_proc.stdin.write(chunk.audio_opus)
                    wav_proc.stdin.flush()

                if chunk.is_final:
                    break

            wav_proc.stdin.close()
            wav_proc.wait()

    except Exception as e:
        print("Audio worker failed:", e)


def run():
    # ── create session directory ──────────────────────────────
    session_id = uuid.uuid4().hex
    session_dir = Path("audios") / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    print(f"Audio session directory: {session_dir}")

    player = subprocess.Popen(
        [
            "ffplay",
            "-nodisp",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
        ],
        stdin=subprocess.PIPE,
    )

    assert player.stdin is not None

    text_queue: queue.Queue[Optional[Tuple[int, str]]] = queue.Queue()
    utterance_index = 0

    try:
        with grpc.insecure_channel("localhost:50051") as channel:
            stub = tts_pb2_grpc.TextToSpeechStub(channel)

            worker = threading.Thread(
                target=audio_worker,
                args=(player.stdin, stub, text_queue, session_dir),
                daemon=True,
            )
            worker.start()

            print("Type text and press Enter (Ctrl+C to quit):")

            while True:
                text = input("> ").strip()
                if text:
                    utterance_index += 1
                    text_queue.put((utterance_index, text))

    except KeyboardInterrupt:
        print("\nExiting…")

    finally:
        text_queue.put(None)
        player.stdin.close()
        player.wait()


if __name__ == "__main__":
    run()
