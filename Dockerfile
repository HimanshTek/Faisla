FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY static static
COPY sample sample
RUN useradd -m faisla && mkdir /data && chown faisla /data
USER faisla
ENV FAISLA_DATA=/data PYTHONUNBUFFERED=1
# One worker on purpose: meetings are processed by threads inside this process, and the database is one SQLite file.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
