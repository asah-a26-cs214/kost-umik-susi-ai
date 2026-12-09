#!/usr/bin/env bash
# Menjalankan sisa batch scraping secara berurutan sampai selesai.
# Stop aman: kill -TERM "$(cat data/runner.pid)"
set -u

cd "$(dirname "$0")/.." || exit 1

TOTAL=${TOTAL:-9501}
LIMIT=${LIMIT:-2000}
WORKERS=${WORKERS:-3}
RATE=${RATE:-1.5}
child=0
previous=-1

stop() {
  echo "[runner] permintaan stop diterima..."
  if [ "$child" -ne 0 ]; then
    kill -TERM "$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
  fi
  echo "[runner] berhenti dengan aman."
  exit 130
}

trap stop TERM INT

while true; do
  if [ -f data/raw_details.jsonl ]; then
    done_count=$(wc -l < data/raw_details.jsonl | tr -d ' ')
  else
    done_count=0
  fi

  if [ "$done_count" -ge "$TOTAL" ]; then
    echo "[runner] selesai: $done_count/$TOTAL listing."
    break
  fi

  if [ "$done_count" -eq "$previous" ]; then
    echo "[runner] tidak ada kemajuan ($done_count/$TOTAL). Cek data/failures.jsonl."
    break
  fi
  previous=$done_count

  echo "[runner] mulai sesi dari $done_count/$TOTAL..."
  python3 scraper/scrape_details.py --limit "$LIMIT" --workers "$WORKERS" --rate "$RATE" &
  child=$!
  wait "$child"
  code=$?
  child=0
  echo "[runner] sesi selesai dengan exit=$code."

  if [ "$code" -ne 0 ]; then
    echo "[runner] berhenti karena exit code $code."
    exit "$code"
  fi
done
