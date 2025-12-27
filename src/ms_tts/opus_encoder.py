import queue
import subprocess
import threading
from typing import IO


class OpusEncoder:
    def __init__(
        self,
        sample_rate: int,
        channels: int,
        bitrate: str = "64k",
    ):
        process = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "s16le",
                "-ar",
                str(sample_rate),
                "-ac",
                str(channels),
                "-i",
                "pipe:0",
                "-c:a",
                "libopus",
                "-b:a",
                bitrate,
                "-f",
                "ogg",
                "pipe:1",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
        )

        if process.stdin is None or process.stdout is None:
            raise RuntimeError("Failed to open FFmpeg pipes")

        self.process = process
        self.stdin: IO[bytes] = process.stdin
        self.stdout: IO[bytes] = process.stdout

        self._queue = queue.Queue()
        self._reader_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self._reader_thread.start()

    def _read_stdout(self):
        while True:
            data = self.stdout.read(4096)
            if not data:
                break
            self._queue.put(data)

    def encode(self, pcm_bytes: bytes):
        self.stdin.write(pcm_bytes)

        # Yield any available Opus data
        while not self._queue.empty():
            yield self._queue.get()

    def close(self):
        self.stdin.close()
        self.process.wait()

        # Drain remaining data
        while not self._queue.empty():
            yield self._queue.get()
