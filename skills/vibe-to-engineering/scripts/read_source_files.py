"""Admit saved files by identity, bound their reads, and return only masked text."""
import codecs
from pathlib import Path
import os
import stat
import unicodedata

import checkpoint
from migration_measure import NON_TEXT_CONTROL
from plan_changes import PlanError, path_key
from plan_file_reader import identity
from plan_measure import admit_project, index_protection, is_secret, secret_identities
from source_mask import mask_source, mask_source_with_lines
from treeview import display_path

MAX_FILE_BYTES = 256 * 1024
SKILL = Path(__file__).resolve().parents[1]
# Git needs HEAD, refs/ and objects/ to apply ignore rules to a plain folder.
# This view ships empty. Only read-only ignore queries use it.
EMPTY_VIEW = SKILL / "assets/inventory-view"


class SourceError(ValueError):
    """A content-free reader refusal with a public path or fixed message."""


def require_source_project(project):
    # Physical identities also catch a different case spelling on macOS.
    # Only ancestor metadata is needed. Do not survey either tree first.
    try:
        tool = identity(SKILL.stat())
        target = identity(project.stat())
        overlaps = (tool == target or any(identity(parent.stat()) == tool for parent in project.parents)
                    or any(identity(parent.stat()) == target for parent in SKILL.parents))
    except OSError:
        raise SourceError("could not identify the project and skill directories") from None
    if overlaps:
        raise SourceError("the project and the trusted skill folder overlap; use a separate project folder")


def public_text(text, names):
    """Apply the same NFC/casefold matching as the map, also inside code and comments."""
    if not names:
        return text
    text = unicodedata.normalize("NFC", text)
    key = text.casefold()
    if not names.terms.search(key):
        return text
    positions = [i for i, ch in enumerate(text) for _ in ch.casefold()]
    out, end = [], 0
    for match in names.terms.finditer(key):
        start, stop = positions[match.start()], positions[match.end()-1] + 1
        if stop > end:
            out.extend((text[end:start], names.public[match.group()]))
            end = stop
    result = "".join(out) + text[end:]
    names.check_text(result)
    return result


def decode(data):
    if data.startswith((codecs.BOM_UTF32_BE, codecs.BOM_UTF32_LE)):
        codec = "utf-32"
    elif data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
        codec = "utf-16"
    else:
        codec = "utf-8-sig"
    try:
        text = data.decode(codec)
    except UnicodeError:
        return None, "undecodable file"
    if NON_TEXT_CONTROL.search(text):
        return None, "binary or control-bearing file"
    return text.replace("\r\n", "\n").replace("\r", "\n"), None


def protected_paths(project, names, labels):
    result = set()
    for label in labels:
        parts = label.split("/")
        if any(part in ("", ".", "..") for part in parts) or "\0" in label:
            raise SourceError("protected path must be a relative saved filename")
        if names:
            names.check_text(label)
        disk = names.disk_path(project, label) if names else label
        result.add(os.fsencode(disk))
    return result


class SourceFiles:
    def __init__(self, project, found, git_project, reader, names=None, extra=()):
        require_source_project(project)
        self.reader, self.names = reader, names
        self.paths = sorted(found.files)
        self.labels = {p: mask_source(display_path(p, names)) for p in self.paths}
        if len(set(self.labels.values())) != len(self.paths):
            raise SourceError("saved paths share a masked label; give each filename a unique public name in the map")
        self.saved = set(self.paths)
        self.ignored = set(found.ignored)
        self.nested = tuple(found.nested)
        self.protected = secret_identities(reader, extra)
        self.private_paths = {p for p, s in reader.files.items() if identity(s) in self.protected}
        self.indexed = set()
        if git_project:
            listing = checkpoint.git(["ls-files", "--stage", "-z"], cwd=project, quiet=True).stdout
            self.indexed = {path_key(p) for p in index_protection(listing, self.private_paths | set(extra))}
        self.reader.verify(())

    def label(self, path):
        if path in self.labels:
            return self.labels[path]
        return mask_source(display_path(path, self.names))

    def unlisted(self, public):
        for path in self.ignored:
            label = self.label(path)
            if public == label or (label.endswith("/") and public.startswith(label)):
                return "ignored path"
        if any(public.startswith(self.label(path)) for path in self.nested):
            return "nested repository"
        if public.split("/")[0] in (checkpoint.STATE_DIR, ".git"):
            return "protected project state"
        return "outside the saved inventory"

    def read(self, path):
        text, reason, _ = self.read_with_lines(path)
        return text, reason

    def read_with_lines(self, path):
        """Return one masked read, its refusal, and source-matcher evidence (line numbers only)."""
        if path not in self.saved:
            return None, self.unlisted(self.label(path)), ()
        with self.reader.measuring(path):
            if path not in self.reader.files:
                raise PlanError("inventory changed after admission")
            info = self.reader.remember(path)
            if is_secret(path) or identity(info) in self.protected:
                return None, "protected file or alias", ()
            if stat.S_ISLNK(info.st_mode):
                return None, "symbolic link", ()
            if not stat.S_ISREG(info.st_mode):
                return None, "not a regular file", ()
            if info.st_nlink != 1:
                return None, "file has another physical name", ()
            if info.st_size and path_key(path) in self.indexed:
                return None, "protected index object", ()
            if info.st_size > MAX_FILE_BYTES:
                return None, "file exceeds %d bytes" % MAX_FILE_BYTES, ()
            data = self.reader.read(path, limit=MAX_FILE_BYTES)
        text, reason = decode(data)
        if reason:
            return None, reason, ()
        try:
            masked, possible = mask_source_with_lines(text, path)
            masked = public_text(masked, self.names)
            if masked.count("\n") != text.count("\n"):
                return None, "masking changed the physical line count", ()
            return masked, None, possible
        except ValueError:
            return None, "masking or name-map limit reached", ()

    def verify(self):
        self.reader.verify(self.saved | self.private_paths |
                           {p for p in self.reader.files if p.rsplit(b"/", 1)[-1].lower() == b".gitignore"})


def open_sources(project, names=None, extra=()):
    require_source_project(project)
    reader = admit_project(project, names, extra)
    tracked = checkpoint.is_git_project(project)
    # Ask about the admitted leaves, avoiding any Git traversal of state and
    # nested repositories (even their .gitignore files may be private).
    paths = sorted(p for p, info in reader.files.items() if stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode))
    args = ["check-ignore", "-z", "--stdin"]
    view = {} if tracked else {"store": EMPTY_VIEW, "work_tree": project}
    raw = checkpoint.git(args, cwd=project, stdin=b"".join(b"./"+p+b"\0" for p in paths),
                         ok=(0, 1), quiet=True, **view).stdout
    ignored = {p[2:] for p in raw.split(b"\0") if p.startswith(b"./")}
    if raw.count(b"\0") != len(ignored) or not ignored.issubset(paths):
        raise SourceError("unrecognized Git ignore listing")
    found = checkpoint.Found([p for p in paths if p not in ignored], ignored, reader.nested_roots, None)
    return SourceFiles(project, found, tracked, reader, names, extra)
