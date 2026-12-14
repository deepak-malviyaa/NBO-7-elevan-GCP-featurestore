#!/usr/bin/env bash
set -Eeuo pipefail
MODE=dry-run; [[ "${1:-}" == "--execute" ]] && MODE=execute
PROJECT_ID=${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)};REGION=${REGION:-asia-south1}
run(){ echo "+ $*"; [[ "$MODE" == execute ]] && "$@" || true; }
echo "Mode=$MODE Project=$PROJECT_ID Region=$REGION"
[[ "$MODE" == execute ]] && { read -r -p "Type $PROJECT_ID: " c; [[ "$c" == "$PROJECT_ID" ]] || exit 1; }
run gcloud run services delete nbo-7eleven-api --project="$PROJECT_ID" --region="$REGION" --quiet
run gcloud bigtable instances delete nbo-7eleven-mvp --project="$PROJECT_ID" --quiet
run bq rm --project_id="$PROJECT_ID" -r -f -d "$PROJECT_ID:nbo_7eleven_mvp"
run gcloud artifacts repositories delete nbo-7eleven-mvp --project="$PROJECT_ID" --location="$REGION" --quiet
