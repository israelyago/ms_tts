import queue
import subprocess
import threading
from typing import Optional

import grpc

from ms_tts.protos import tts_pb2, tts_pb2_grpc


def audio_worker(audio_sink, stub, text_queue: queue.Queue[Optional[str]]):
    try:
        while True:
            text = text_queue.get()
            if text is None:
                break

            request = tts_pb2.TTSRequest(text=text)

            for chunk in stub.TTS(request):
                if chunk.audio_opus:
                    audio_sink.write(chunk.audio_opus)
                    audio_sink.flush()

                if chunk.is_final:
                    break

    except Exception as e:
        print("Audio worker failed:", e)


def run():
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

    text_queue: queue.Queue[Optional[str]] = queue.Queue()

    try:
        with grpc.insecure_channel("localhost:50051") as channel:
            stub = tts_pb2_grpc.TextToSpeechStub(channel)

            worker = threading.Thread(
                target=audio_worker,
                args=(player.stdin, stub, text_queue),
                daemon=True,
            )
            worker.start()

            print("Type text and press Enter (Ctrl+C to quit):")

            while True:
                text = input("> ").strip()
                if text:
                    text_queue.put(text)

    except KeyboardInterrupt:
        print("\nExiting…")

    finally:
        text_queue.put(None)
        player.stdin.close()
        player.wait()


if __name__ == "__main__":
    run()
