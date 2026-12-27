#!/bin/sh
# Public Publisher test files from Apache POI (Apache License 2.0). See SOURCES.md.
set -eu
cd "$(dirname "$0")"
COMMIT=6776fd3a34045d7cb1b2f9539b34ef9dccddbc59
rm -rf .poi publisher
git init -q .poi
git -C .poi remote add origin https://github.com/apache/poi.git
git -C .poi config core.sparseCheckout true
echo "test-data/publisher/*" > .poi/.git/info/sparse-checkout
git -C .poi fetch -q --depth 1 --filter=blob:none origin "$COMMIT"
git -C .poi checkout -q FETCH_HEAD
mkdir publisher
cp .poi/test-data/publisher/*.pub publisher/
rm -f publisher/clusterfuzz-*.pub   # deliberately corrupted, used by POI for crash testing
rm -rf .poi
ls publisher | wc -l
