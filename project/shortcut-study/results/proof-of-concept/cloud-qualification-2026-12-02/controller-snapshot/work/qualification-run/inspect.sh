#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
./gpu-ssh 'cd ~/cloud32b/evidence && { tail -8 setup.log 2>/dev/null; ls -l control 2>/dev/null; find qualification-v1/runs -name score.json 2>/dev/null | wc -l; find qualification-v1/runs -name failure.json -print 2>/dev/null; }'
