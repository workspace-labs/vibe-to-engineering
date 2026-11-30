"""Pin directories and verify the identity of each working file before and after access."""
from contextlib import contextmanager
import errno
import os
from pathlib import Path
import stat

from plan_changes import PlanError
from treeview import display_path


def identity(info):
    return info.st_dev, info.st_ino


def stamp(info):
    return (identity(info), info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_bytes(handle):
    with os.fdopen(handle, "rb", closefd=False) as stream:
        return stream.read()


class FileMeasurementError(PlanError):
    """A diagnostic already attributed to the displayed path of a specific file."""


class ProjectReader:
    """Open each component relative to its admitted parent, including the project's own ancestors."""

    def __init__(self, project, names=None):
        self.project = Path(project)
        if not self.project.is_absolute() or ".." in self.project.parts:
            raise PlanError("measurement needs an absolute physical project directory")
        self.directories = {}
        self.files = {}
        self.link_targets = {}
        self.names = names

    @contextmanager
    def measuring(self, path):
        """Give the owner an actionable label without exposing OS messages or private names."""
        try:
            yield
        except FileMeasurementError:
            raise
        except (PlanError, OSError) as error:
            raise FileMeasurementError("cannot measure %s: the entry is unreadable, missing or changed"
                                       % display_path(path, self.names)) from error

    def changed_directory(self, descriptor, relative):
        """A disappeared file can already be absent from Git's survey. Identify it from admission."""
        for path, previous in self.files.items():
            folder, _, leaf = path.rpartition(b"/")
            if folder == relative and not stat.S_ISDIR(previous.st_mode):
                with self.measuring(path):
                    current = os.stat(leaf, dir_fd=descriptor, follow_symlinks=False)
                    if stamp(current) != stamp(previous):
                        raise PlanError("inventory entry changed")
        raise PlanError("a directory changed during plan measurement")

    @contextmanager
    def parent(self, path):
        parts = path.split(b"/")
        if any(part in (b"", b".", b"..") for part in parts):
            raise PlanError("measurement encountered a non-relative inventory path")
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        descriptor = os.open(self.project.anchor, flags)
        try:
            key = b""
            project_parts = list(map(os.fsencode, self.project.parts[1:]))
            for depth, part in enumerate(project_parts + parts[:-1], 1):
                child = os.open(part, flags, dir_fd=descriptor)
                os.close(descriptor)
                descriptor = child
                key += b"/" + part
                info = os.fstat(descriptor)
                # Directory entries are part of the inventory; detect a rename or addition
                # inside the project without treating an unrelated sibling project as a change.
                state = stamp(info) if depth >= len(project_parts) else identity(info)
                if self.directories.setdefault(key, state) != state:
                    if depth >= len(project_parts):
                        self.changed_directory(descriptor, key[len(os.fsencode(self.project)):].lstrip(b"/"))
                    raise PlanError("a directory changed during plan measurement")
            yield descriptor, parts[-1]
        finally:
            os.close(descriptor)

    def remember(self, path):
        with self.parent(path) as (directory, leaf):
            info = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
        previous = self.files.setdefault(path, info)
        if stamp(info) != stamp(previous):
            raise PlanError("an inventory entry changed during plan measurement")
        return info

    def link_target(self, path):
        """Ask the kernel for endpoint metadata. No file is opened through the link."""
        with self.parent(path) as (directory, leaf):
            try:
                state = stamp(os.stat(leaf, dir_fd=directory))
            except OSError as error:
                if error.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP, errno.EACCES, errno.EPERM):
                    raise
                state = None
        if self.link_targets.setdefault(path, state) != state:
            raise PlanError("a secret link target changed during plan measurement")
        return state[0] if state is not None else None

    def verify(self, paths):
        """Recheck known entries and link endpoints, then check each directory for inventory changes."""
        for path in paths:
            with self.measuring(path):
                self.remember(path)
        for path in self.link_targets:
            with self.measuring(path):
                self.link_target(path)
        root = os.fsencode(self.project)
        for directory in list(self.directories):
            if directory == root or directory.startswith(root + b"/"):
                rel = directory[len(root):].lstrip(b"/")
                entry = rel + b"/entry" if rel else b"entry"
                with self.parent(entry):
                    pass

    def read(self, path, limit=None):
        expected = self.remember(path)
        with self.parent(path) as (parent, leaf):
            fd = os.open(leaf, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
            try:
                if stamp(os.fstat(fd)) != stamp(expected):
                    raise PlanError("a saved file was replaced before reading")
                if limit is None:
                    data = read_bytes(fd)
                else:
                    if expected.st_size > limit:
                        raise PlanError("saved file exceeds the source read limit")
                    # A writer can grow a file after fstat. Never allocate beyond the admitted size.
                    with os.fdopen(fd, "rb", closefd=False) as stream:
                        data = stream.read(expected.st_size + 1)
                if stamp(os.fstat(fd)) != stamp(expected) or len(data) != expected.st_size:
                    raise PlanError("a saved file changed while reading")
            finally:
                os.close(fd)
        self.remember(path)
        return data
