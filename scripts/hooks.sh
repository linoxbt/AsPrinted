#!/bin/sh
# Installs the two git hooks. Run once after cloning.
set -eu
cd "$(git rev-parse --show-toplevel)"
printf '#!/bin/sh\npython3 scripts/check_words.py && python3 scripts/scorecard.py --check\n' > .git/hooks/pre-commit
printf '#!/bin/sh\npython3 scripts/check_words.py --message "$1"\n' > .git/hooks/commit-msg
chmod +x .git/hooks/pre-commit .git/hooks/commit-msg
echo "hooks installed"
