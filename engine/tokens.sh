#!/usr/bin/env bash
# Token SPEND lens — a thin wrapper over the off-the-shelf `ccusage` (ryoppippi/ccusage).
# oversteer does NOT measure your bill; ccusage does it well. This just makes it one command
# and documents that the token-spend lens is delegated, not reinvented. See TOKEN-SPEND.md.
#
#   ./tokens.sh            -> ccusage session   (default)
#   ./tokens.sh daily      -> per day
#   ./tokens.sh monthly    -> per month
#   ./tokens.sh blocks     -> per 5-hour billing block
#   ./tokens.sh --help     -> ccusage help
set -euo pipefail
exec npx -y ccusage@latest "${@:-session}"
