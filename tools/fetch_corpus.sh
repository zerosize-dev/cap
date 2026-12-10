#!/bin/sh
# Fetch the standard JSON benchmark corpus (simdjson's jsonexamples, Apache-2.0) into bench/data.
set -eu
dest="$(cd "$(dirname "$0")/.." && pwd)/bench/data"
base="https://raw.githubusercontent.com/simdjson/simdjson/master/jsonexamples"
mkdir -p "$dest"
for f in twitter.json citm_catalog.json canada.json github_events.json apache_builds.json \
         instruments.json numbers.json random.json mesh.json mesh.pretty.json update-center.json \
         twitterescaped.json gsoc-2018.json marine_ik.json tree-pretty.json; do
  [ -s "$dest/$f" ] || curl -fsSL "$base/$f" -o "$dest/$f"
done
echo "corpus in $dest"
