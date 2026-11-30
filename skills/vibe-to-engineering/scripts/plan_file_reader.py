"""Pin directories and verify the identity of each working file before and after access."""
from contextlib import contextmanager
import os
from pathlib import Path
import stat

from plan_changes import PlanError


def identity(info):
    return info.st_dev, info.st_ino


def stamp(info):
    return (identity(info), info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_bytes(handle):
    with os.fdopen(handle, "rb", closefd=False) as stream:
        return stream.read()


class ProjectReader:
    """Open each component relative to its admitted parent, including the project's own ancestors."""

    def __init__(self, project):
        self.project = Path(project)
        if not self.project.is_absolute() or ".." in self.project.parts:
            raise PlanError("measurement needs an absolute physical project directory")
        self.directories = {}
        self.files = {}
        self.link_dependencies = {}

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
        """Identify an in-project secret link's endpoint using only names and metadata.
        Resolve components in kernel order (including parent steps after an intermediate
        link), but never open through a link, even when inspecting directory metadata."""
        pending = [path]
        resolved = []
        links = 0
        while pending:
            part, *rest = pending.pop(0).split(b"/")
            pending = rest + pending
            if part in (b".", b""):
                continue
            if part == b"..":
                if not resolved:
                    raise PlanError("a secret link leads outside the project; cannot establish its identity")
                resolved.pop()
                continue
            rel = b"/".join(resolved + [part])
            try:
                info = self.remember(rel)
            except (FileNotFoundError, NotADirectoryError):
                self.link_dependencies[rel] = False
                return None
            if self.link_dependencies.get(rel) is False:
                raise PlanError("a missing secret link target appeared during plan measurement")
            self.link_dependencies[rel] = True
            if stat.S_ISLNK(info.st_mode):
                links += 1
                if links > 40:
                    raise PlanError("a secret link chain is too deep to identify its target")
                with self.parent(rel) as (directory, leaf):
                    target = os.readlink(leaf, dir_fd=directory)
                self.remember(rel)
                if target.startswith(b"/"):
                    base = os.fsencode(self.project)
                    if target != base and not target.startswith(base + b"/"):
                        raise PlanError("a secret link leads outside the project; cannot establish its identity")
                    resolved = []
                    target = target[len(base):].lstrip(b"/")
                pending.insert(0, target)
            else:
                resolved.append(part)
                if pending and not stat.S_ISDIR(info.st_mode):
                    return None
        if not resolved:
            raise PlanError("a secret link names the project directory")
        name = b"/".join(resolved)
        info = self.remember(name)
        if not stat.S_ISREG(info.st_mode):
            raise PlanError("a secret link target is not a regular file")
        return name

    def verify(self, paths):
        """Verify admitted directories even for an empty survey, and every alias
        resolution dependency, including missing components of dangling links."""
        root = os.fsencode(self.project)
        for directory in list(self.directories):
            if directory == root or directory.startswith(root + b"/"):
                rel = directory[len(root):].lstrip(b"/")
                entry = rel + b"/entry" if rel else b"entry"
                with self.parent(entry):
                    pass
        for path in set(paths) | self.link_dependencies.keys():
            try:
                self.remember(path)
            except (FileNotFoundError, NotADirectoryError):
                if self.link_dependencies.get(path) is False:
                    continue
                raise
            if self.link_dependencies.get(path) is False:
                raise PlanError("a missing secret link target appeared during plan measurement")

    def read(self, path):
        expected = self.remember(path)
        with self.parent(path) as (parent, leaf):
            fd = os.open(leaf, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
            try:
                if stamp(os.fstat(fd)) != stamp(expected):
                    raise PlanError("a saved file was replaced before reading")
                data = read_bytes(fd)
                if stamp(os.fstat(fd)) != stamp(expected) or len(data) != expected.st_size:
                    raise PlanError("a saved file changed while reading")
            finally:
                os.close(fd)
        self.remember(path)
        return data
