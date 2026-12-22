FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# O yt-dlp usa o Deno para resolver os desafios em JavaScript do YouTube.
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api.py .
COPY conversor/ conversor/

RUN useradd --create-home app
USER app

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# O Railway define a porta em PORT. Um único worker, pois o andamento fica em memória.
CMD ["sh", "-c", "exec uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
