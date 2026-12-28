#!/bin/sh
# Refuse to run open to the public: without a token, anyone could upload files for everyone to see.
set -e
: "${CORROBORIX_REVIEW_TOKEN:?Set CORROBORIX_REVIEW_TOKEN}"
: "${CORROBORIX_PASSWORD:?Set CORROBORIX_PASSWORD (at least 12 characters)}"
# The account may already exist after a restart that kept the disk.
corroborix account add approver --name "Demo approver" --role approver || true
unset CORROBORIX_PASSWORD
exec python -m uvicorn corroborix.api.app:app --host 0.0.0.0 --port "${PORT:-8000}" --log-level warning
