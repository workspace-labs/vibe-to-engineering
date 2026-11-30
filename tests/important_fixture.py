"""Empty completed current-plan sections used with synthetic renderer fixtures."""
from pathlib import Path
import re

TEMPLATE = Path(__file__).resolve().parents[1] / "skills/vibe-to-engineering/assets/plan-template.html"
EMPTY_TOTALS = "Listed: 0. Opened in full: 0. Opened in part: 0. Not read: 0. Added: 0."


def complete_empty(document):
    return (document.replace("{{IMPORTANT_TOTALS}}", EMPTY_TOTALS).replace("{{IMPORTANT_ROWS}}", "")
            .replace("{{IMPORTANT_UNREAD}}", "0"))


def empty_sections():
    template = complete_empty(TEMPLATE.read_text(encoding="utf-8"))
    return ('<section id="summary"><div id="key-notice"></div></section>' + "".join(
        re.search('<section class="sheet" id="' + section + '".*?</section>', template, re.S)[0]
        for section in ("important-files", "outside-structure")))


def save_empty_record(html):
    html.with_name(html.name + ".important-files.json").write_bytes(b'{"schema":1,"rows":[]}')
