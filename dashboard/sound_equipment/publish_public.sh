#!/usr/bin/env bash
# Publish the Sound Equipment page to the church website:
#   https://riveroflifegrmi.org/audio-equipment-sale.html
#
# The public copy is the Equipment Inventory sheet only. The Valuation Notes
# sheet is internal pricing research (lowest acceptable prices) and stays on
# the dashboard. Assets go in an audio-equipment-sale/ folder beside the page.
#
# riveroflifegrmi.org is an addon domain on the americansjewelry.com HostGator
# account; its document root is ~/public_html/rivertest2.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
HOST="tinman72@americansjewelry.com"
DOCROOT="public_html/rivertest2"
PAGE="audio-equipment-sale.html"
ASSETS="audio-equipment-sale"
SSH_OPTS=(-o IdentitiesOnly=yes -i "$HOME/.ssh/id_ed25519")

BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT
mkdir -p "$BUILD/$ASSETS/images"
cp "$HERE/sound-equipment.css" "$HERE/sound-equipment.js" "$BUILD/$ASSETS/"
cp "$HERE"/images/*.jpg "$BUILD/$ASSETS/images/"

python3 - "$HERE/index.html" "$BUILD/$PAGE" "$ASSETS" <<'PY'
import re, sys
src, dst, assets = sys.argv[1:]
html = open(src, encoding="utf-8").read()
# Drop the Valuation Notes sheet and its tab.
html, n1 = re.subn(r'<div class="sheet" id="sheet-notes".*?</table>\n</div>\n', "", html, flags=re.S)
html, n2 = re.subn(r'\s*<button[^>]*data-sheet="sheet-notes"[^>]*>.*?</button>', "", html)
# Drop the internal "where this came from" comment.
html = re.sub(r"<!-- Clone of .*?-->\n", "", html, flags=re.S)
html = html.replace("<title>Sound Equipment</title>", "<title>Church Audio Equipment for Sale</title>")
for name in ("sound-equipment.css", "sound-equipment.js"):
    html = html.replace(f'"{name}"', f'"{assets}/{name}"')
html = html.replace('src="images/', f'src="{assets}/images/')
if n1 != 1 or n2 != 1 or "Valuation" in html:
    sys.exit("could not strip the Valuation Notes sheet; nothing published")
open(dst, "w", encoding="utf-8").write(html)
PY

SSH_AUTH_SOCK="" ssh "${SSH_OPTS[@]}" "$HOST" "mkdir -p $DOCROOT/$ASSETS/images"
SSH_AUTH_SOCK="" scp -q "${SSH_OPTS[@]}" -r "$BUILD/$ASSETS/." "$HOST:$DOCROOT/$ASSETS/"
SSH_AUTH_SOCK="" scp -q "${SSH_OPTS[@]}" "$BUILD/$PAGE" "$HOST:$DOCROOT/$PAGE"
echo "Published https://riveroflifegrmi.org/$PAGE"
