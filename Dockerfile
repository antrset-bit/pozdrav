# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . /app

# Non-root user (optional)
RUN useradd -ms /bin/bash appuser && chown -R appuser:appuser /app
USER appuser

# Environment defaults
ENV GOOGLE_SHEETS_SHEET=Sheet1     LOG_FILE=/app/pozdravlyzer.log

# Telegram uses long polling; no ports exposed
CMD ["python", "pozdravlyzer_bot.py"]
