import logging
import os
import sys
from concurrent import futures
from pathlib import Path

import grpc
import structlog
from dotenv import load_dotenv
from piper import PiperVoice

from ms_tts.interceptors.request_id import RequestIdInterceptor
from ms_tts.opus_encoder import OpusEncoder
from ms_tts.protos import tts_pb2, tts_pb2_grpc

load_dotenv()


def get_logger():
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S.%f", utc=False),
    ]
    if sys.stderr.isatty():
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.NOTSET),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )
    return structlog.get_logger()


log = get_logger()


class TTS(tts_pb2_grpc.TextToSpeechServicer):
    def __init__(self, model_path: Path, model_config_path: Path) -> None:
        super().__init__()
        self.piper_voice = PiperVoice.load(
            model_path=model_path, config_path=model_config_path, use_cuda=False
        )

    def TTS(self, request, context):
        log.info("Received TTS request", text=request.text)

        try:
            encoder = None
            channels = None

            for chunk in self.piper_voice.synthesize(request.text):
                if encoder is None:
                    encoder = OpusEncoder(
                        sample_rate=chunk.sample_rate,
                        channels=chunk.sample_channels,
                        bitrate="64k",
                    )
                    channels = chunk.sample_channels

                for opus_bytes in encoder.encode(chunk.audio_int16_bytes):
                    yield tts_pb2.TTSChunk(
                        audio_opus=opus_bytes,
                        sample_rate=48000,
                        channels=channels,
                        is_final=False,
                    )

            # Flush encoder
            if encoder:
                for opus_bytes in encoder.close():
                    yield tts_pb2.TTSChunk(
                        audio_opus=opus_bytes,
                        sample_rate=48000,
                        channels=channels,
                        is_final=False,
                    )

            yield tts_pb2.TTSChunk(is_final=True)
            log.info("TTS stream completed")

        except Exception:
            log.exception("TTS streaming failed")
            raise


def main(model_path: Path, model_config_path: Path):
    port = "50051"
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=[RequestIdInterceptor()],
    )
    tts_pb2_grpc.add_TextToSpeechServicer_to_server(
        TTS(model_path=model_path, model_config_path=model_config_path), server
    )
    server.add_insecure_port("[::]:" + port)
    server.start()
    log.info("Server started, listening on " + port)
    server.wait_for_termination()


if __name__ == "__main__":
    try:
        PIPER_MODEL_PATH = os.getenv("PIPER_MODEL_PATH")
        PIPER_MODEL_CONFIG_PATH = os.getenv("PIPER_MODEL_CONFIG_PATH")
        if PIPER_MODEL_PATH is None or PIPER_MODEL_CONFIG_PATH is None:
            raise ValueError("PIPER_MODEL_PATH and PIPER_MODEL_CONFIG_PATH must be set")

        model_path = Path(PIPER_MODEL_PATH)
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")

        model_config_path = Path(PIPER_MODEL_CONFIG_PATH)
        if not model_config_path.is_file():
            raise FileNotFoundError(f"Model JSON file not found: {model_config_path}")

        main(model_path, model_config_path)
    except Exception as e:
        log.exception(e)
        sys.exit(1)
