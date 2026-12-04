"""Measure saved working files for the plan without opening protected files or following links."""
from fnmatch import fnmatchcase
from hashlib import sha256
import os
from pathlib import Path
import stat

from checkpoint import current_inventory_view, is_git_project, survey
from gitrun import git
from migration_measure import FileMeasure, measure_text
from plan_changes import PlanError, path_key
from plan_file_reader import ProjectReader, identity
from treeview import display_path
from watched import SECRET_FILES


def require_separate_project(project):
    # Physical identities also catch a different case spelling on macOS.
    # Only ancestor metadata is needed. Do not survey either tree first.
    skill = Path(__file__).resolve().parents[1]
    try:
        tool = identity(skill.stat())
        target = identity(project.stat())
        overlaps = (tool == target or any(identity(parent.stat()) == tool for parent in project.parents)
                    or any(identity(parent.stat()) == target for parent in skill.parents))
    except OSError:
        raise PlanError("could not identify the project and skill directories") from None
    if overlaps:
        raise PlanError("the project and the trusted skill folder overlap; use a separate project folder")


def protected_paths(project, names, labels):
    result = set()
    for label in labels:
        parts = label.split("/")
        if any(part in ("", ".", "..") for part in parts) or "\0" in label:
            raise PlanError("protected path must be a relative saved filename")
        if names:
            names.check_text(label)
        disk = names.disk_path(project, label) if names else label
        result.add(os.fsencode(disk))
    return result


def is_secret(path):
    leaf = os.fsdecode(path.rsplit(b"/", 1)[-1]).lower()
    return any(fnmatchcase(leaf, pattern) for pattern in SECRET_FILES)


def index_protection(listing, extra=()):
    """Collect all known protected blob identities before considering any ordinary name.
    Include every index stage. Never ask Git to read or convert worktree files or blobs."""
    entries = []
    extra_names = {path_key(path) for path in extra}
    protected = set()
    for record in listing.split(b"\0"):
        if record:
            header, name = record.split(b"\t", 1)
            _, oid, _ = header.split()
            entries.append((name, oid))
            if is_secret(name) or path_key(name) in extra_names:
                protected.add(oid)
    return {name for name, oid in entries if oid in protected}


def configured_excludes(project, git_project):
    """Git expands its own configured path. Its default is XDG_CONFIG_HOME/git/ignore."""
    configured = git(["config", "--path", "--null", "--get", "core.excludesFile"], cwd=project,
                     quiet=True, ok=(0, 1))
    if configured.returncode:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.environ.get("HOME", ""), ".config")
        path = Path(base) / "git/ignore"
    else:
        if not configured.stdout.endswith(b"\0"):
            raise PlanError("cannot identify the configured Git excludes file")
        if configured.stdout == b"\0":
            return []
        path = Path(os.fsdecode(configured.stdout[:-1]))
    if path.is_absolute():
        return [path]
    # Git can run from the root of an enclosing worktree, or from the project
    # for the private inventory of a plain folder. Screen both interpretations.
    roots = {project}
    if git_project:
        top = git(["rev-parse", "--show-toplevel"], cwd=project, quiet=True).stdout
        roots.add(Path(os.fsdecode(top[:-1])))
    return [root / path for root in roots]


def secret_identities(reader, extra=()):
    """Include secret names in ignored folders and any endpoint their links identify."""
    protected = set()
    extra_names = {path_key(path) for path in extra}
    for path, original in reader.files.items():
        if (is_secret(path) or path_key(path) in extra_names) and not stat.S_ISDIR(original.st_mode):
            with reader.measuring(path):
                info = reader.remember(path)
                protected.add(identity(info))
                if stat.S_ISLNK(info.st_mode):
                    endpoint = reader.link_target(path)
                    if endpoint is not None:
                        protected.add(endpoint)
    return protected


def hidden_alias(reader, unknown, allowed):
    """Look only at metadata when a linked rule has a name outside the admitted tree.

    A package-store hard link outside the project is fine. A second name in
    state, Git internals or a nested repository must not become an ignore-rule read.
    """
    if not unknown:
        return False
    folders = [b".git", b".vibe-to-engineering"] + [p.rstrip(b"/") for p in reader.nested_roots]
    while folders:
        folder = folders.pop()
        try:
            with reader.parent(folder) as (parent, leaf):
                info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            continue
        if identity(info) in unknown:
            return True
        if stat.S_ISDIR(info.st_mode):
            with reader.parent(folder + b"/entry") as (directory, _):
                for name in os.listdir(directory):
                    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    child = folder + b"/" + os.fsencode(name)
                    if identity(info) in unknown and child not in allowed:
                        return True
                    if stat.S_ISDIR(info.st_mode):
                        folders.append(child)
    return False


def check_ignore_rules(project, rules, protected, names, reader):
    """Before Git consults ignore rules, detect known physical aliases using metadata alone."""
    git_project = is_git_project(project, include_ignored=True)
    rule_paths = [project / os.fsdecode(name) for name in rules] + configured_excludes(project, git_project)
    allowed = set()
    if git_project:
        raw = git(["rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
                  cwd=project, quiet=True).stdout
        path = Path(os.fsdecode(raw[:-1]))
        if not raw.endswith(b"\n") or not path.is_absolute():
            raise PlanError("cannot identify the repository's exclude file")
        rule_paths.append(path)
        if project in path.parents:
            allowed.add(os.fsencode(path.relative_to(project)))
    linked = {}
    for path in rule_paths:
        try:
            info = path.stat()
        except OSError:
            continue  # No verified endpoint. Git handles missing or unreadable rules as usual.
        reason = None
        if (identity(info) in protected or is_secret(os.fsencode(path))
                or (path.is_symlink() and is_secret(os.fsencode(path.resolve())))):
            reason = " is the same physical file as a known secret"
        elif not stat.S_ISREG(info.st_mode):
            reason = " is not a regular file"
        if reason:
            label = "an ignore rule file"
            if project in path.parents and ".." not in path.parts:
                label += " (%s)" % display_path(os.fsencode(path.relative_to(project)), names)
            raise PlanError(label + reason)
        if info.st_nlink > 1 or (project in path.parents and path.is_symlink()):
            linked[identity(info)] = info.st_nlink
    if linked:
        for info in reader.files.values():
            inode = identity(info)
            if inode in linked:
                linked[inode] -= 1
        if hidden_alias(reader, {inode for inode, missing in linked.items() if missing}, allowed):
            raise PlanError("an ignore rule file has another physical name in protected project metadata")



def admit_project(project, names=None, extra=()):
    """Capture metadata before Git consults ignore rules or lists the saved names.
    Git itself reads ignore rules; nested repositories have their own inventory."""
    reader = ProjectReader(project, names)
    rules = []
    reader.nested_roots = set()
    try:
        pending = [b""]
        while pending:
            folder = pending.pop()
            prefix = folder + b"/" if folder else b""
            with reader.parent(prefix + b"entry") as (directory, _):
                leaves = [os.fsencode(name) for name in os.listdir(directory)]
                if folder and b".git" in leaves:
                    reader.nested_roots.add(folder + b"/")
                    continue
                for leaf in leaves:
                    if leaf == b".git" or (not folder and leaf == b".vibe-to-engineering"):
                        continue
                    rel = prefix + leaf
                    with reader.measuring(rel):
                        info = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
                    reader.files[rel] = info
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(rel)
                    if leaf.lower() == b".gitignore":
                        rules.append(rel)
        for path in extra:
            entry = reader.files.get(path)
            if entry is None or stat.S_ISDIR(entry.st_mode):
                raise PlanError("a declared protected filename is missing or names a directory; check its public label")
        check_ignore_rules(project, rules, secret_identities(reader, extra), names, reader)
        return reader
    except OSError as error:
        raise PlanError("cannot admit the inventory before Git reads the project ignore rules") from error


def measure_saved(project, found, git_project=False, reader=None, names=None, extra=(), identities=None):
    """Measure ordinary saved files after identifying aliases by inode and Git index object."""
    admitted = reader is not None
    reader = reader or ProjectReader(project, names)
    candidates = list(dict.fromkeys(list(found.files) + [p for p in found.ignored if is_secret(p)]))
    entries = {}
    for path in candidates:
        with reader.measuring(path):
            if admitted and path not in reader.files:
                raise PlanError("the saved inventory changed after admission")
            entries[path] = reader.remember(path)

    if admitted:
        reader.verify(())  # the Git survey may have outlived the admitted names
    physical = secret_identities(reader, extra)
    secret_paths = {path for path, info in reader.files.items() if identity(info) in physical}
    indexed = set()
    if git_project:
        listing = git(["ls-files", "--stage", "-z"], cwd=project, quiet=True).stdout
        indexed = {path_key(p) for p in index_protection(listing, secret_paths | set(extra))}

    result = {}
    for path in found.files:
        info = entries[path]
        if stat.S_ISLNK(info.st_mode):
            entry = FileMeasure("symbolic link", 0)
        elif path in secret_paths or (info.st_size and path_key(path) in indexed):
            entry = FileMeasure("secret file", 0)
        elif not stat.S_ISREG(info.st_mode):
            raise PlanError("cannot measure %s: expected a regular file or symbolic link"
                            % display_path(path, reader.names))
        else:
            with reader.measuring(path):
                data = reader.read(path)
                entry = measure_text(data)
                if identities is not None and entry.kind == "text":
                    identities[path] = (entry.lines, sha256(data).hexdigest())
        result[path] = entry
    rule_paths = {path for path in reader.files if path.rsplit(b"/", 1)[-1].lower() == b".gitignore"}
    reader.verify(set(candidates) | secret_paths | rule_paths)
    return result


def current_source_identities(project, labels, protected, names):
    """Repeat the original privacy checks, reading only files that supply pending allocations."""
    extra = protected_paths(project, names, protected)
    reader = admit_project(project, names, extra=extra)
    paths = {os.fsencode(names.disk_path(project, label) if names else label): label for label in labels}
    with current_inventory_view(project) as (store, git_project):
        found = survey(project, store, git_project)
        selected = found._replace(files=sorted(paths.keys() & set(found.files)))
        identities = {}
        measure_saved(project, selected, git_project, reader=reader, extra=extra, identities=identities)
    return {paths[path]: value for path, value in identities.items()}
