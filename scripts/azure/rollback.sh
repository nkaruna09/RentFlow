#!/usr/bin/env bash
# Shift traffic back to a previous revision (docs/deployment.md §Rollback).
#
#   scripts/azure/rollback.sh <staging|production> <api|web> [revision]
#
# Without [revision], targets the most recent *active* revision other than the
# one serving now. deploy-revision.sh keeps the previous release active after
# every deploy and deactivates revisions that fail their health check, so this
# is the last good release, never an abandoned one. Only if nothing else is
# active does it fall back to the newest provisioned inactive revision, which is
# re-activated first.
# Traffic only moves once the target answers its health check on its own URL.
#
# This does NOT undo database migrations. Check that the target release works
# with the current schema (migrations are backward compatible by policy), and
# only run `alembic downgrade` after confirming it is safe for that revision.

source "$(dirname "$0")/lib.sh"

[[ $# -ge 2 ]] || die "usage: $0 <staging|production> <api|web> [revision]"
rentflow_env "$1"
case "$2" in
  api) app=$API_APP; health_path=/api/v1/health/ready; healthy='^200$' ;;
  web) app=$WEB_APP; health_path=/; healthy='^(200|30[1278])$' ;;
  *) die "component must be 'api' or 'web'" ;;
esac

serving=$(serving_revision "$app")
target=${3:-}
if [[ -z "$target" ]]; then
  target=$(az containerapp revision list -n "$app" -g "$RESOURCE_GROUP" \
    --query "sort_by([?name != '$serving' && properties.active], &properties.createdTime)[-1].name" -o tsv)
  if [[ -z "$target" ]]; then
    warn "no other active revision of $app; falling back to the newest inactive one"
    target=$(az containerapp revision list -n "$app" -g "$RESOURCE_GROUP" --all \
      --query "sort_by([?name != '$serving' && properties.provisioningState == 'Provisioned'], &properties.createdTime)[-1].name" -o tsv)
  fi
fi
[[ -n "$target" ]] || die "no earlier revision of $app to roll back to"
[[ "$target" != "$serving" ]] || die "$target is already serving"

log "$app: rolling back $serving -> $target"
active=$(az containerapp revision show -n "$app" -g "$RESOURCE_GROUP" --revision "$target" \
  --query properties.active -o tsv)
if [[ "$active" != true ]]; then
  log "Re-activating $target"
  az containerapp revision activate -n "$app" -g "$RESOURCE_GROUP" --revision "$target" -o none
fi

url="https://$(az containerapp revision show -n "$app" -g "$RESOURCE_GROUP" --revision "$target" \
  --query properties.fqdn -o tsv)$health_path"
code=000
for _ in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 30 "$url" || true)
  [[ "$code" =~ $healthy ]] && break
  sleep 10
done
[[ "$code" =~ $healthy ]] || die "$url answered HTTP $code; traffic left on $serving"

az containerapp ingress traffic set -n "$app" -g "$RESOURCE_GROUP" --revision-weight "$target=100" -o none
log "$app now serves $target (was $serving). To undo: $0 $ENVIRONMENT $2 $serving"
