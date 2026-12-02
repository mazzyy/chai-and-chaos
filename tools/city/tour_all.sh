#!/bin/bash
# Render the city tour one place at a time (each in its own short editor run, so memory stays low). Saves nothing.
#   tools/city/tour_all.sh empress jamshed seaview airport
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
for P in "$@"; do
  rm -rf "$REPO/build/check/city_tour_$P"
  JR_PLACES=$P JR_PERF=0 JR_RADIUS=450 JR_FIRST=120 "$REPO/tools/city/ue_check.sh" city_tour.py "city_tour_$P" 15
  sleep 15
done
echo "all done" > "$REPO/build/check/city_tour_all.status"
