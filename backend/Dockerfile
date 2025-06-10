FROM python:3.10

WORKDIR /app
COPY . /app

# Install system dependencies for audio processing
RUN apt-get update && apt-get install -y \
    flac \
    portaudio19-dev \
    python3-pyaudio \
    && rm -rf /var/lib/apt/lists/*

RUN pip install -r requirements.txt

CMD ["python", "app.py"]

