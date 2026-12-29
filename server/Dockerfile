FROM python:3.13.18-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/rexy
COPY server/requirements.txt server/
RUN python -m pip install --only-binary=:all: --no-cache-dir -r server/requirements.txt && python -m pip check \
 && useradd --create-home --uid 10001 rexy \
 && mkdir -p docs logs assets/voice && chown rexy:rexy docs logs assets/voice server
COPY .env.example ./
COPY knowledge/ knowledge/
COPY server/app/ server/app/
COPY server/run.py server/
USER rexy
HEALTHCHECK --interval=15s --timeout=5s --retries=6 CMD ["python","-c","import urllib.request as u,json; import sys; sys.exit(0 if json.load(u.urlopen('http://127.0.0.1:8765/health',timeout=3))['status']=='ok' else 1)"]
CMD ["python","server/run.py"]
