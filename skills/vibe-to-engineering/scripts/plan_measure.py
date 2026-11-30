"""Measure saved working files for the plan without opening protected files or following links."""
from collections import Counter
from fnmatch import fnmatchcase
import os
from pathlib import Path
import stat

from checkpoint import is_git_project
from gitrun import git
from migration_measure import FileMeasure, measure_text
from plan_changes import PlanError, path_key
from plan_file_reader import ProjectReader, identity
from watched import SECRET_FILES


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


def check_ignore_rules(project, reader, rules, secret_paths):
    """Screen working rule files and the repository's info/exclude before Git uses them."""
    # --stage on its own lists index entries without consulting ignore rules or
    # opening a working file. The include_ignored branch retains sparse-index
    # protection and avoids is_git_project's usual check-ignore query.
    rule_info = [reader.remember(path) for path in rules]
    git_project = is_git_project(project, include_ignored=True)
    outside_rules = configured_excludes(project, git_project)
    indexed = set()
    if git_project:
        listing = git(["ls-files", "--stage", "-z"], cwd=project, quiet=True).stdout
        indexed = {path_key(p) for p in index_protection(listing, secret_paths)}
        if any(path_key(path) in indexed for path in rules):
            raise PlanError("an ignore rule shares a protected Git object; cannot safely read it")
        # Use the common repository's actual file even in a linked worktree. Only
        # inspect its metadata, with the same directory-component no-follow rule.
        raw = git(["rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
                  cwd=project, quiet=True).stdout
        path = Path(os.fsdecode(raw[:-1]))
        if not raw.endswith(b"\n") or not path.is_absolute():
            raise PlanError("cannot identify the repository's exclude file")
        outside_rules.append(path)
        secret_paths.update(p for p in reader.files if path_key(p) in indexed)
    for path in outside_rules:
        if path == Path(os.devnull):
            continue
        if not path.is_absolute() or ".." in path.parts or is_secret(os.fsencode(path)):
            raise PlanError("the Git excludes file is protected or its location cannot be verified")
        if project in path.parents and path_key(os.fsencode(path.relative_to(project))) in indexed:
            raise PlanError("the Git excludes file shares a protected Git object")
        try:
            info = ProjectReader(Path(path.anchor)).remember(os.fsencode(path.relative_to(path.anchor)))
        except FileNotFoundError:
            pass
        else:
            rule_info.append(info)
    sizes = {reader.files[p].st_size for p in secret_paths if stat.S_ISREG(reader.files[p].st_mode)}
    for info in rule_info:
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size in sizes:
            raise PlanError("an ignore rule file may be linked or share protected content; "
                            "cannot safely ask Git to read it")


def admit_project(project):
    """Capture metadata before Git consults ignore rules or lists the saved names.
    Git itself reads .gitignore files. Refuse a rule file that may be a protected
    alias before invoking Git; nested repositories have their own inventory."""
    reader = ProjectReader(project)
    rules, secrets = [], []
    try:
        pending = [b""]
        while pending:
            folder = pending.pop()
            prefix = folder + b"/" if folder else b""
            with reader.parent(prefix + b"entry") as (directory, _):
                leaves = [os.fsencode(name) for name in os.listdir(directory)]
                if folder and b".git" in leaves:
                    continue
                for leaf in leaves:
                    if leaf == b".git" or (not folder and leaf == b".vibe-to-engineering"):
                        continue
                    rel = prefix + leaf
                    info = os.stat(leaf, dir_fd=directory, follow_symlinks=False)
                    reader.files[rel] = info
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(rel)
                    elif is_secret(rel):
                        secrets.append(rel)
                    if leaf.lower() == b".gitignore":
                        rules.append(rel)
        secret_paths = set(secrets)
        for path in secrets:
            if stat.S_ISLNK(reader.files[path].st_mode):
                target = reader.link_target(path)
                if target is not None:
                    secret_paths.add(target)
        check_ignore_rules(project, reader, rules, secret_paths)
        return reader
    except OSError as error:
        raise PlanError("cannot admit the inventory before Git reads the project ignore rules") from error


def measure_saved(project, found, git_project=False, reader=None):
    """Only saved files enter the totals. Ignored secret names contribute metadata for alias protection."""
    admitted = reader is not None
    reader = reader or ProjectReader(project)
    candidates = list(dict.fromkeys(list(found.files) + [p for p in found.ignored if is_secret(p)]))
    if admitted and any(path not in reader.files for path in candidates):
        raise PlanError("the saved inventory changed after admission")
    try:
        if admitted:
            reader.verify(())  # the Git survey may have outlived the admitted names
        entries = {path: reader.remember(path) for path in candidates}
        secret_paths = {path for path in entries if is_secret(path)}
        for path in list(secret_paths):
            if stat.S_ISLNK(entries[path].st_mode):
                target = reader.link_target(path)
                if target is not None:
                    secret_paths.add(target)
        physical = {identity(reader.files[path]) for path in secret_paths}
        secret_paths.update(path for path, info in entries.items() if identity(info) in physical)
        if git_project:
            listing = git(["ls-files", "--stage", "-z"], cwd=project, quiet=True).stdout
            indexed = {path_key(p) for p in index_protection(listing, secret_paths)}
            secret_paths.update(path for path in entries if path_key(path) in indexed)

        # Matching index IDs establish a conservative exclusion. Differing or absent IDs
        # cannot prove different current bytes. For an unidentifiable equal-size copy,
        # refuse before reading either side instead of opening a protected file to compare.
        protected_sizes = {reader.files[path].st_size for path in secret_paths
                           if stat.S_ISREG(reader.files[path].st_mode)}
        aliases = Counter(identity(info) for info in entries.values())
        result = {}
        for number, path in enumerate(found.files, 1):
            info = entries[path]
            if stat.S_ISLNK(info.st_mode):
                entry = FileMeasure("symbolic link", 0)
            elif path in secret_paths:
                entry = FileMeasure("secret file", 0)
            elif not stat.S_ISREG(info.st_mode):
                raise PlanError("saved file %d is not a regular file or symbolic link" % number)
            elif info.st_nlink != aliases[identity(info)]:
                raise PlanError("saved file %d has a hard link whose identity cannot be checked" % number)
            elif info.st_size in protected_sizes:
                if info.st_size:
                    raise PlanError("saved file %d has the same size as a protected file; "
                                    "cannot rule out shared content without reading it" % number)
                entry = FileMeasure("secret file", 0)  # two empty files have identical bytes
            else:
                entry = measure_text(reader.read(path))
            result[path] = entry
        reader.verify(set(candidates) | secret_paths)
    except OSError as error:
        raise PlanError("cannot measure every saved file: an entry is unreadable, missing or changed") from error
    return result
