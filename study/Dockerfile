# Tahuti Study: a private build of Tahuti with your whole library inside.
# Build it with study/build-private.sh, which passes your folders in as
# named build contexts (nothing is copied into the repository):
#   library  -> your eBooks/Esoteric folder
#   deck     -> your folder of Thoth card pictures
# Never push this image to a public registry: it contains your books.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils \
      ocrmypdf tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "fastapi>=0.110" "uvicorn>=0.29"

# 1. Your library, then its index. Docker caches these layers: code changes
#    rebuild in seconds, and the index is only rebuilt when the library changes.
COPY --from=library --chmod=0755 . /srv/library
COPY tahuti/__init__.py tahuti/library.py tahuti/paths.py /app/tahuti/
COPY study/app/indexer.py /app/app/indexer.py
ARG OCR_MODE=garbled
RUN OCR_MODE="$OCR_MODE" python /app/app/indexer.py

# 2. Your deck pictures.
COPY --from=deck --chmod=0755 . /srv/deck

# 3. Thelemic Day, fetched from where it's published. Change DAY_VERSION to
#    pick up a newer version of the app.
ARG THELEMIC_DAY_URL=""
ARG DAY_VERSION=1
COPY study/app/fetch_day.py /app/app/fetch_day.py
RUN THELEMIC_DAY_URL="$THELEMIC_DAY_URL" python /app/app/fetch_day.py /app/app/static/day

# 4. The app itself.
COPY tahuti/ /app/tahuti/
COPY study/sourcemap/ /app/sourcemap/
COPY study/app/ /app/app/

RUN useradd --system --uid 1000 --home /data tahuti && mkdir -p /data && chown tahuti /data
USER tahuti
ENV XDG_DATA_HOME=/data TZ=America/New_York PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8080
WORKDIR /app
# HOST and PORT let it run on the host's network (to reach Ollama there) while
# still listening only on 127.0.0.1; see build-private.sh.
ENV HOST=0.0.0.0 PORT=8080
CMD ["sh", "-c", "exec python -m uvicorn --app-dir /app/app server:app --host \"$HOST\" --port \"$PORT\""]
