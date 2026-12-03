"""FU-1 review candidate: offline package/library identity; never loads native code."""
from dataclasses import asdict, dataclass
import hashlib
import hmac
import os
from pathlib import Path
import re
import stat
import subprocess

MEMBER = 'usr/lib/libmongoose_j2534.so.0.1.0'
DEFAULT = '/usr/lib/libmongoose_j2534.so'
PACKAGE = 'mongoose-j2534-cachyos'
SHA256 = re.compile(r'[0-9a-f]{64}\Z')


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def open_regular(path):
    """Avoid blocking on a FIFO and reject symlink substitution at the final component."""
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('regular file required')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('regular file required')
        return os.fdopen(fd, 'rb', buffering=0)
    except BaseException:
        os.close(fd)
        raise


def snapshot(path):
    """Resolve once, hash an open regular file, detect ordinary concurrent changes."""
    path = Path(path)
    if not path.is_absolute():
        raise ValueError('absolute library path required')
    resolved = path.resolve(strict=True)
    with open_regular(resolved) as f:
        before = os.fstat(f.fileno())
        sha = digest(f)
        after = os.fstat(f.fileno())
    def stamp(s):
        return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stamp(before) != stamp(after) or stamp(after) != stamp(resolved.stat()) or path.resolve(strict=True) != resolved:
        raise ValueError('library changed during verification')
    return (str(resolved), sha, stamp(after))


def archive_member(archive, member):
    archive.seek(0)
    result = subprocess.run(['/usr/bin/bsdtar', '-xOf', '-', member], stdin=archive,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
    if not result.stdout:
        raise ValueError('empty package member')
    return result.stdout


def package_reference(package, pinned_sha, *, extract=archive_member):
    """An owner-pinned archive, not the unstripped build output, is the reference."""
    if not isinstance(pinned_sha, str) or not SHA256.fullmatch(pinned_sha):
        raise ValueError('independently recorded lowercase package SHA-256 required')
    path = Path(package)
    if not path.is_absolute():
        raise ValueError('absolute package path required')
    with open_regular(path.resolve(strict=True)) as archive:
        actual = digest(archive)
        if not hmac.compare_digest(actual, pinned_sha):
            raise ValueError('package SHA-256 mismatch')
        info = extract(archive, '.PKGINFO').decode('utf-8', errors='strict')
        fields = {}
        for line in info.splitlines():
            key, sep, value = line.partition(' = ')
            if sep and key in ('pkgname', 'pkgver', 'arch'):
                if key in fields:
                    raise ValueError('duplicate package metadata')
                fields[key] = value
        if fields.get('pkgname') != PACKAGE or fields.get('arch') != 'x86_64' or not fields.get('pkgver'):
            raise ValueError('unexpected package metadata')
        member = extract(archive, MEMBER)
        if not member:
            raise ValueError('empty library member')
        archive.seek(0)
        if not hmac.compare_digest(digest(archive), pinned_sha):
            raise ValueError('package changed during extraction')
    return {'package_sha256': actual, 'package_version': fields['pkgver'],
            'library_sha256': hashlib.sha256(member).hexdigest(), 'member': MEMBER}


def installed_identity(path):
    """Use the package database for ownership/version, not as the hash reference."""
    def query(*args):
        return subprocess.run(['/usr/bin/pacman', *args], capture_output=True,
                              text=True, timeout=10, check=True).stdout.strip()
    if query('-Qoq', path) != PACKAGE or query('-Qoq', DEFAULT) != PACKAGE:
        raise ValueError('unexpected installed package owner')
    name, version = query('-Q', PACKAGE).split()
    if name != PACKAGE:
        raise ValueError('unexpected installed package name')
    return version


@dataclass(frozen=True)
class Verification:
    eligible: bool
    reasons: tuple[str, ...]
    expected_sha256: str | None = None
    observed_sha256: str | None = None
    resolved_path: str | None = None
    fingerprint: tuple | None = None
    package_sha256: str | None = None
    package_version: str | None = None

    def report(self):
        result = asdict(self)
        result.pop('fingerprint')
        return result


def verify(library, reference=None, *, environment_ok=False, owner=installed_identity,
           default=DEFAULT, expected_path='/' + MEMBER):
    """Fail closed for acceptance. Development callers may separately choose to load unpinned code."""
    reasons = []
    if not environment_ok:
        reasons.append('SDK or loader environment not acceptance-eligible')
    if reference is None:
        reasons.append('trusted package reference missing')
    path = sha = stamp = None
    expected = archive_sha = version = None
    try:
        path, sha, stamp = snapshot(library)
        if str(library) != default or path != expected_path:
            reasons.append('non-default library path is development-only')
    except (OSError, ValueError, RuntimeError):
        reasons.append('library unavailable or changed')
    if reference is not None:
        try:
            expected = reference['library_sha256']
            archive_sha = reference['package_sha256']
            version = reference['package_version']
            if (not SHA256.fullmatch(expected) or not SHA256.fullmatch(archive_sha)
                    or not isinstance(version, str) or not version or reference['member'] != MEMBER):
                raise ValueError('invalid reference')
            if sha is None or not hmac.compare_digest(sha, expected):
                reasons.append('selected library hash mismatch')
            if path is not None and owner(path) != version:
                reasons.append('installed package version mismatch')
        except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError):
            expected = archive_sha = version = None
            reasons.append('invalid reference or package ownership unavailable')
    return Verification(not reasons, tuple(reasons), expected, sha, path, stamp, archive_sha, version)


def recheck(library, previous):
    """After load, detect ordinary substitution; this is NOT proof of mapped bytes or attestation."""
    if not previous.eligible:
        return False
    try:
        path, sha, stamp = snapshot(library)
        return (path == previous.resolved_path and sha == previous.observed_sha256
                and stamp == previous.fingerprint)
    except (OSError, ValueError, RuntimeError):
        return False
