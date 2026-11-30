"""Keep a prefix of source output, reserving room for exact omission and search totals."""
from typing import NamedTuple

MAX_OUTPUT_LINES = 400
MAX_OUTPUT_CHARS = 32000
MAX_LINE_CHARS = 800


def terminal(text):
    return "".join(ch if ch.isprintable() else ascii(ch)[1:-1] for ch in text)


class Position(NamedTuple):
    file_number: int
    label: str
    line: int  # 0 is a file-level notice

    def file_label(self):
        # An extremely long displayed path must not crowd out the explanation.
        return self.label if len(self.label) <= MAX_OUTPUT_CHARS // 6 else "file #%d in selection order" % self.file_number

    def describe(self):
        return ("%s:%d" % (self.file_label(), self.line) if self.line else self.file_label() + " (file notice)")


class Output:
    def __init__(self):
        self.prefix = []
        self.chars = 0
        self.first_missing = None
        self.last = None
        self.lines = self.notices = 0

    def add(self, position, text):
        self.last = position
        if position.line:
            self.lines += 1
        else:
            self.notices += 1
        if self.first_missing is not None:
            return
        if position.line:
            visible = terminal(text[:MAX_LINE_CHARS])
            if len(text) > MAX_LINE_CHARS:
                visible += " … [%d masked-text characters omitted]" % (len(text) - MAX_LINE_CHARS)
            row = "%s:%d  %s" % (position.label, position.line, visible)
        else:
            row = position.label + ": " + text
        size = len(row) + 1  # include the newline eventually printed by main
        if self.chars + size > MAX_OUTPUT_CHARS or len(self.prefix) >= MAX_OUTPUT_LINES:
            self.first_missing = position
        else:
            self.prefix.append((position, row))
            self.chars += size

    def finish(self, summary):
        shown = sum(bool(p.line) for p, _ in self.prefix)
        while True:
            omitted = self.lines - shown
            missing_notices = self.notices - (len(self.prefix) - shown)
            footer = summary(shown, omitted)
            if self.first_missing:
                footer.append("%d source lines and %d file notices omitted from %s through %s in display order." %
                              (omitted, missing_notices, self.first_missing.describe(), self.last.describe()))
            if (len(self.prefix) + len(footer) <= MAX_OUTPUT_LINES and
                    self.chars + sum(len(line) + 1 for line in footer) <= MAX_OUTPUT_CHARS):
                return "\n".join([row for _, row in self.prefix] + footer)
            position, row = self.prefix.pop()
            shown -= bool(position.line)
            self.chars -= len(row) + 1
            self.first_missing = position
