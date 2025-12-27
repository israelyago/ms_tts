# Text to Speech
This project implements a microservice that converts text to speech (Opus encoded). The service uses gRPC for communication with the client, with streaming audio.

## Run in a container
Build the image with:
```sh
podman build -t ms-tts .
```

Run with (Make sure you downloaded your models before running):
```sh
podman run \
  --rm \
  -p 50051:50051 \
  -e PIPER_MODEL_PATH=/app/models/en_GB-alba-medium.onnx \
  -e PIPER_MODEL_CONFIG_PATH=/app/models/en_GB-alba-medium.onnx.json \
  -v "$(pwd)/models/en_GB-alba-medium.onnx:/app/models/en_GB-alba-medium.onnx:ro" \
  -v "$(pwd)/models/en_GB-alba-medium.onnx.json:/app/models/en_GB-alba-medium.onnx.json:ro" \
  localhost/ms-tts
```


## Setup locally
### Downloading a model
To download a model, run:
```sh
uv run python src/download.py en_GB-alba-medium --download-dir models/
```

### Testing the service
1. Make sure to create a `.env` file following the `.env.example` file.
1. To locally test the service, start the server:
    ```sh
    uv run ./src/main.py
    ```

    Then, in another terminal:
    ```sh
    uv run ./src/test_tts.py
    ```

### Development
After changing protos schema, run:
```sh
uv run python -m grpc_tools.protoc \
  -I=src \
  --python_out=src \
  --pyi_out=src \
  --grpc_python_out=src \
  src/ms_tts/protos/tts.proto
```