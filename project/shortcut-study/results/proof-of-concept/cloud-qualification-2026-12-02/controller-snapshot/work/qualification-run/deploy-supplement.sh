#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
S=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-continuation-v1
sha="$1"
test "$(shasum -a 256 "../ece750-work/$S/resume.py" | cut -c1-64)" = "$sha"
./gpu-ssh "umask 077; cd ~/cloud32b; mkdir -p 'checkout/$S'; cat > 'checkout/$S/resume.py'; printf '%s  %s\n' '$sha' 'checkout/$S/resume.py' | sha256sum -c -" < "../ece750-work/$S/resume.py"
./gpu-ssh 'umask 077; cat > ~/cloud32b/subject-continuation.sh' < subject-continuation.sh
