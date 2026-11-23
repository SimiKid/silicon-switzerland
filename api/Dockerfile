# Class poll backend. Python standard library only, no packages installed.
# Build context is the repository root (see compose.yaml). The counters live in /app/api/data,
# a named volume, and are deleted by the presenter's reset.
FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN adduser -D -H -u 10001 poll && mkdir -p api/data && chown poll api/data
COPY api/server.py api/server.py
# proposals.json gives the valid proposal ids, class_lookup.json (once it exists) the prediction
COPY web/data/ web/data/
USER poll
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8000/api/poll/health > /dev/null || exit 1
CMD ["python", "api/server.py", "--host", "0.0.0.0", "--port", "8000"]
