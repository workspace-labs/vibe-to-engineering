"""Locate the project and open its state paths without following links."""
import contextlib
import os
from pathlib import Path
import re
import stat

from gitrun import Fail, git, is_link, refuse_sparse_index

STATE_DIR = ".vibe-to-engineering"
PLAN = "Engineering-Migration-Plan.html"
LEDGER = "ledger.md"
MAP_DATA = "migration-map.json"


def resolve_project(raw):
    project = Path(raw).expanduser().resolve()
    if not project.is_dir():
        raise Fail("project folder not found: %s" % project)
    if project == Path(project.anchor) or project == Path.home().resolve():
        raise Fail("%s is a home folder or a file-system root, not a project — pass the project's own folder" % project)
    if STATE_DIR in project.parts:
        raise Fail("the project folder cannot be inside %s" % STATE_DIR)
    return project


def is_git_project(project, *, include_ignored=False):
    """True when the folder is inside a git work tree whose repository does not ignore it. Only a folder with no
    `.git` entry anywhere up to the root — which git calls "not a git repository (or any of the parent
    directories)" — follows the plain-folder rules: a repository git refuses to open, whether another user's folder
    or a `.git` file whose pointer is broken, stops the command, because those rules would drop its tracked files
    that match an ignore rule (NEW-1)."""
    inside = git(["rev-parse", "--is-inside-work-tree"], cwd=project, ok=(0, 128), english=True)
    if inside.returncode != 0:
        message = inside.stderr.decode("utf-8", "replace").strip()
        entries, device = [], os.stat(str(project)).st_dev
        for folder in [project] + list(project.parents):
            try:
                if os.stat(str(folder)).st_dev != device:
                    break  # git looks no further than the file system the project is on
            except OSError:
                break
            if os.path.lexists(str(folder / ".git")):
                entries.append(folder / ".git")
        if entries:
            raise Fail("git cannot open the repository at %s — %s" % (entries[0], message))
        if re.search(r"^fatal: not a git repository \(or any (of the parent directories|parent up to mount point)",
                     message, re.M):
            return False
        raise Fail("git cannot open the repository this folder belongs to — %s" % message)
    if inside.stdout.strip() != b"true":
        return False
    git_dir = os.fsdecode(git(["rev-parse", "--absolute-git-dir"], cwd=project).stdout.rstrip(b"\n"))
    refuse_sparse_index(git_dir, "the project's git repository at %s" % git_dir)  # before git reads its index (G11)
    return include_ignored or git(["check-ignore", "-q", "."], cwd=project, ok=(0, 1, 128)).returncode != 0


class TrackedState(Fail):
    """A fixed diagnostic can also be shown for a confidential project."""


def require_untracked_state(project):
    """A self-ignore file only covers new paths. Query the index without refreshing it."""
    # Plain folders need no Git process. A Git worktree or submodule has a .git
    # entry (directory or file) at its root; retain the existing refusal on an unreadable index.
    directories = (project, *project.parents)
    if not any(os.path.lexists(folder / ".git") for folder in directories):
        return
    if not is_git_project(project, include_ignored=True):
        return
    tracked = git(["ls-files", "--cached", "-z", "--", ":(icase,literal)" + STATE_DIR],
                  cwd=project, fixed_pathspec=True)
    if tracked.stdout:
        raise TrackedState("Git already tracks an entry in " + STATE_DIR + ". Stop before writing private "
                           "records. The owner must decide how to handle its tracking or use a clean project copy.")


def regular_file(path, missing_ok=False):
    """Use lstat so even a dangling link is distinguishable from a missing file."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing_ok:
            return None
        raise
    if is_link(str(path)) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Fail("%s is linked or is not a regular file" % path)
    return info


@contextlib.contextmanager
def project_directory_fd(project, parts):
    """Hold the checked directory for relative file operations on macOS."""
    flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    directory = os.open(project.anchor, flags)
    try:
        for piece in (*project.parts[1:], *parts):
            child = os.open(piece, flags, dir_fd=directory)
            os.close(directory)
            directory = child
        yield directory
    finally:
        os.close(directory)


@contextlib.contextmanager
def project_file(project, parts):
    """Open a regular, unlinked file under project without following any link on macOS."""
    path = project.joinpath(*parts)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with contextlib.ExitStack() as opened:
        if os.open in os.supports_dir_fd:
            directory = opened.enter_context(project_directory_fd(project, parts[:-1]))
            fd = os.open(parts[-1], flags, dir_fd=directory)
            opened.callback(os.close, fd)
        else:
            # Also used when exercising the pure validation path on unsupported platforms.
            for parent in path.parents:
                if parent == project:
                    break
                if is_link(str(parent)) or not stat.S_ISDIR(parent.lstat().st_mode):
                    raise Fail("%s is not a regular directory" % parent)
            before = regular_file(path)
            fd = os.open(path, flags | getattr(os, "O_BINARY", 0))
            opened.callback(os.close, fd)
            if not os.path.samestat(before, os.fstat(fd)):
                raise Fail("%s changed while being opened" % path)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise Fail("%s is linked or is not a regular file" % path)
        with open(fd, "rb", closefd=False) as source:
            yield source
