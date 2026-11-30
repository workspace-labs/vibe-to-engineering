"""Bind evidence to the verified final checkpoint without rereading working-file contents."""
import hashlib
import json
import os
import re

from gitrun import Fail
from watched import watched_names

FINAL_LABEL = re.compile(r"(?P<prefix>r[1-9][0-9]*-)?[0-9]{2,}-final\Z")
DISK_MARK = "evidence-disk-v1: "
RECEIPT = ".verified-final"


def disk_witness(found):
    """Fingerprint file identity and metadata independently of the mounted device number."""
    digest = hashlib.sha256()

    def add(record):
        digest.update(json.dumps(record, ensure_ascii=True, separators=(",", ":")).encode("ascii") + b"\n")

    for category, paths in (("ignored", found.ignored), ("nested", found.nested)):
        for rel in sorted(paths):
            add((category, os.fsdecode(rel)))
    for name in sorted([os.fsdecode(rel) for rel in found.files] + watched_names(found.ignored)):
        info = found.disk.lstat(os.fsencode(name))
        identity = (info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        add((name,) + identity)
    return {"sha256": digest.hexdigest()}


def require_disk(witness, found):
    if witness is None:
        raise Fail("the final checkpoint has no on-disk evidence fingerprint")
    if disk_witness(found) != witness:
        raise Fail("the current project differs from the final checkpoint (inventory or file metadata changed)")


def receipt_bytes(label, commit):
    return (label + " " + commit + "\n").encode("ascii")


def record_verified(project, label, commit):
    # The enclosing verify transaction already holds the live state directory lock.
    from checkpoint import require_untracked_state
    from planstate import publish, snapshot
    from store_transaction import ACTIVE
    tx = ACTIVE.get()
    if tx is None:
        raise Fail("final checkpoint verification needs the locked state directory")
    require_untracked_state(project)
    info, old = snapshot(tx.state_fd, RECEIPT)
    data = receipt_bytes(label, commit)
    if old != data:
        ignore, _ = snapshot(tx.state_fd, ".gitignore")
        publish(project, tx.project_fd, tx.state_fd, {RECEIPT: (info, data)}, ignore)
