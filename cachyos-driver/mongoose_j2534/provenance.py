"""FU-1 provenance: verify the installed package against an independently pinned package archive.

Standard library only, and no imports from the rest of the SDK, so it can run on its own from the reviewed
Git checkout (never from the supplied archive) before the installed SDK is trusted:

    python3 -I cachyos-driver/mongoose_j2534/provenance.py --package /abs/path/pkg.pkg.tar.zst \
        --package-sha256 <recorded digest>

Exit status: 0 verified, 1 verification failed, 2 usage error, 3 internal error. The archive digest is
checked before bsdtar is ever started, and the verifier reports whether its own source equals the
archive's provenance.py (a mismatch fails: the package was not built from the reviewed verifier).

What this establishes, and what it does not:
- The reference is the makepkg package archive (stripped library), accepted only when its SHA-256 equals a
  digest the owner recorded at build time. The digest is never derived from the archive during acceptance.
- Installed library, SDK sources, packaged bytecode and entry points are compared byte for byte with the
  archive members; unexpected module artifacts in the SDK directory fail the check. pacman ownership and
  version are supplementary, not content evidence.
- After the native load, /proc/self/maps must show the verified file (device, inode, path) and nothing that
  conflicts with it. This identifies the mapped file; it does not prove every mapped byte, and dependencies
  (libstdc++, libgcc_s, libc) and the Python interpreter are not verified.
- A modified verifier cannot attest to itself: run the standalone check from the reviewed checkout for an
  independent result. None of this protects against a compromised privileged host, and a check-to-load race
  remains (narrowed by the fingerprint and mapping checks, not eliminated).
"""
import argparse
import hashlib
import hmac
import importlib.machinery
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import stat
import subprocess
import sys
import tarfile
import time

PACKAGE = 'mongoose-j2534-cachyos'
ARCH = 'x86_64'
DEFAULT_LIBRARY = '/usr/lib/libmongoose_j2534.so'
LIBRARY_MEMBER = 'usr/lib/libmongoose_j2534.so.0.1.0'
LIBRARY_LINKS = (('usr/lib/libmongoose_j2534.so', 'libmongoose_j2534.so.0'),
                 ('usr/lib/libmongoose_j2534.so.0', 'libmongoose_j2534.so.0.1.0'))
LIBRARY_PREFIX = 'libmongoose_j2534'
ENTRY_POINTS = ('usr/bin/mongoose-sdk', 'usr/bin/mongoose-health', 'usr/bin/mongoose-doctor')
SDK_MEMBER = re.compile(r'(usr/lib/python3\.[0-9]+/site-packages/mongoose_j2534)/(.+)\Z')
REQUIRED_SDK = ('__init__.py', '__main__.py', 'abi.py', 'core.py', 'health.py', 'provenance.py')
BSDTAR = '/usr/bin/bsdtar'
PACMAN = '/usr/bin/pacman'
MAX_ARCHIVE_BYTES = 64 << 20      # compressed package
MAX_TAR_BYTES = 128 << 20         # decompressed tar stream produced by bsdtar
MAX_PKGINFO_BYTES = 64 << 10
MAX_TOOL_OUTPUT = 1 << 20         # pacman output
TOOL_TIMEOUT = 30.0
SHA256 = re.compile(r'[0-9a-f]{64}\Z')
PKGVER = re.compile(r'(?:[0-9]+:)?([0-9A-Za-z._+]+)-[0-9]+(?:\.[0-9]+)?\Z')
EXECUTABLE_SUFFIXES = tuple(sorted(set(importlib.machinery.all_suffixes()) | {'.pth'}))
STAGES = ('preload', 'postload', 'before_open', 'after_close')
LIMITATIONS = (
    'File and mapping identity, not attestation: every mapped byte is not proven.',
    'Dependencies (libstdc++, libgcc_s, libc) and the Python interpreter are not verified.',
    'A modified installed verifier cannot attest to itself; run the standalone check from the reviewed checkout.',
    'Not protection against a compromised privileged host or a modified pacman database.',
    'A check-to-load race remains; it is narrowed by fingerprint and /proc/self/maps checks.',
)


class ProvenanceError(ValueError):
    """A normalized verification failure with a stable reason code."""
    def __init__(self, code, detail=''):
        self.code, self.detail = code, detail
        super().__init__(f'{code}: {detail}' if detail else code)


# ---------------------------------------------------------------- helpers

_PRIVATE_PATH = re.compile(r'(?<![\w.<])/(?!usr/|dev/|proc/|sys/)[^\s:\'",;)]+')

def redact(value):
    """Keep system paths; replace other absolute paths (home directories, build trees) in text."""
    return _PRIVATE_PATH.sub('<path>', value) if isinstance(value, str) else value


def run_bounded(args, *, stdin_fd=None, limit, timeout=TOOL_TIMEOUT):
    """Run a fixed tool with bounded stdout and wall time. Normalizes every failure to ProvenanceError."""
    name = os.path.basename(args[0])
    try:
        proc = subprocess.Popen(args, stdin=stdin_fd if stdin_fd is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
                                env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'})
    except FileNotFoundError:
        raise ProvenanceError('tool_missing', name) from None
    except OSError as exc:
        raise ProvenanceError('tool_failed', f'{name}: {exc.strerror}') from None
    out, err, deadline = bytearray(), bytearray(), time.monotonic() + timeout
    sel = selectors.DefaultSelector()
    try:
        sel.register(proc.stdout, selectors.EVENT_READ)
        sel.register(proc.stderr, selectors.EVENT_READ)
        while sel.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                raise ProvenanceError('tool_timeout', f'{name} exceeded {timeout:g} s')
            for key, _ in sel.select(left):
                chunk = os.read(key.fd, 1 << 16)
                if not chunk:
                    sel.unregister(key.fileobj)
                elif key.fileobj is proc.stdout:
                    out += chunk
                    if len(out) > limit:
                        raise ProvenanceError('output_too_large', f'{name} output exceeded {limit} bytes')
                elif len(err) < 2048:
                    err += chunk[:2048 - len(err)]
        try:
            code = proc.wait(timeout=max(deadline - time.monotonic(), 0.001))
        except subprocess.TimeoutExpired:
            raise ProvenanceError('tool_timeout', f'{name} exceeded {timeout:g} s') from None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        sel.close()
        proc.stdout.close()
        proc.stderr.close()
    if code != 0:
        message = err.decode('utf-8', 'replace').strip().splitlines()
        raise ProvenanceError('tool_failed', f'{name} exit {code}' + (f': {message[0][:200]}' if message else ''))
    return bytes(out)


def _open_regular(path):
    """Open the final component without following a symlink and without blocking on a FIFO."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise ProvenanceError('not_regular_file', str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ProvenanceError('not_regular_file', str(path))
    return fd


def _digest_fd(fd):
    os.lseek(fd, 0, os.SEEK_SET)
    h = hashlib.sha256()
    while chunk := os.read(fd, 1 << 20):
        h.update(chunk)
    return h.hexdigest()


def _stamp(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def snapshot(path):
    """Resolve once, hash the open regular file, and detect ordinary concurrent change or retargeting."""
    path = Path(path)
    if not path.is_absolute():
        raise ProvenanceError('path_not_absolute', str(path))
    try:
        resolved = path.resolve(strict=True)
        fd = _open_regular(resolved)
    except ProvenanceError:
        raise
    except (OSError, RuntimeError) as exc:
        raise ProvenanceError('file_unavailable', f'{path}: {getattr(exc, "strerror", exc)}') from None
    try:
        before = os.fstat(fd)
        sha = _digest_fd(fd)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    try:
        again = resolved.stat(follow_symlinks=False)
        same_target = path.resolve(strict=True) == resolved
    except (OSError, RuntimeError):
        raise ProvenanceError('file_changed', str(path)) from None
    if _stamp(before) != _stamp(after) or _stamp(after) != _stamp(again) or not same_target:
        raise ProvenanceError('file_changed', str(path))
    return str(resolved), sha, _stamp(after)


def environment_status(env=None, isolated=None):
    """Standalone environment check (the SDK passes its own, stricter health.acceptance() result instead)."""
    env = os.environ if env is None else env
    isolated = bool(sys.flags.isolated) if isolated is None else isolated
    reasons = []
    loaders = [k for k in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'LD_AUDIT') if env.get(k)]
    if loaders:
        reasons.append('native loader overrides are set: ' + ', '.join(loaders))
    if not isolated:
        reasons.append('verifier not run in Python isolated mode (-I)')
    return {'eligible': not reasons, 'reasons': reasons}


# ---------------------------------------------------------------- the pinned archive

def archive_members(fd, *, bsdtar=None, limit=MAX_TAR_BYTES, timeout=TOOL_TIMEOUT):
    """bsdtar only decompresses (package -> plain pax tar); names, types and duplicates are checked here,
    exactly, so bsdtar's pattern matching never selects members."""
    os.lseek(fd, 0, os.SEEK_SET)
    data = run_bounded([bsdtar or BSDTAR, '-cf', '-', '--format=pax', '@-'], stdin_fd=fd, limit=limit, timeout=timeout)
    members = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as tar:
            for info in tar:
                name = info.name
                while name.startswith('./'):
                    name = name[2:]
                name = name.rstrip('/')
                parts = PurePosixPath(name).parts
                if not name or name.startswith('/') or '..' in parts:
                    raise ProvenanceError('invalid_member_name', repr(info.name))
                if name in members:
                    raise ProvenanceError('duplicate_member', name)
                if info.isreg():
                    members[name] = ('file', tar.extractfile(info).read())
                elif info.issym():
                    members[name] = ('symlink', info.linkname)
                elif info.isdir():
                    members[name] = ('dir', None)
                else:
                    members[name] = ('other', None)
    except tarfile.TarError as exc:
        raise ProvenanceError('archive_unreadable', str(exc)) from None
    return members


def _member_file(members, name, missing_code):
    kind, data = members.get(name, (None, None))
    if kind is None:
        raise ProvenanceError(missing_code, name)
    if kind != 'file':
        raise ProvenanceError('member_type_invalid', f'{name} is {kind}')
    return data


def _parse_pkginfo(data):
    if len(data) > MAX_PKGINFO_BYTES:
        raise ProvenanceError('pkginfo_invalid', 'too large')
    try:
        text = data.decode('utf-8', errors='strict')
    except UnicodeDecodeError:
        raise ProvenanceError('pkginfo_invalid', 'not UTF-8') from None
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition(' = ')
        if sep and key in ('pkgname', 'pkgbase', 'pkgver', 'arch'):
            if key in fields:
                raise ProvenanceError('pkginfo_invalid', f'duplicate {key}')
            fields[key] = value
    if fields.get('pkgname') != PACKAGE:
        raise ProvenanceError('wrong_package', fields.get('pkgname', '<missing>'))
    if fields.get('arch') != ARCH:
        raise ProvenanceError('wrong_architecture', fields.get('arch', '<missing>'))
    if not PKGVER.fullmatch(fields.get('pkgver', '')):
        raise ProvenanceError('pkginfo_invalid', 'pkgver missing or malformed')
    return fields


class Reference:
    """Built only by build_reference() from a pinned archive; never deserialized from a caller."""
    __slots__ = ('package_sha256', 'archive_name', 'package_version', 'buildinfo_sha256', 'library_sha256',
                 'sdk_dir', 'sdk_version', 'files', 'verifier_sha256')

    def __init__(self, **values):
        for key in self.__slots__:
            object.__setattr__(self, key, values[key])

    def __setattr__(self, key, value):
        raise AttributeError('Reference is immutable')

    def summary(self):
        return {'recorded_package_sha256': self.package_sha256, 'archive': self.archive_name,
                'name': PACKAGE, 'version': self.package_version, 'arch': ARCH,
                'buildinfo_sha256': self.buildinfo_sha256, 'library_sha256': self.library_sha256,
                'sdk_dir': '/' + self.sdk_dir, 'sdk_version': self.sdk_version,
                'verifier_sha256': self.verifier_sha256, 'verified_files': 1 + len(self.files)}


def build_reference(package, recorded_sha256, *, bsdtar=None, tar_limit=MAX_TAR_BYTES, timeout=TOOL_TIMEOUT):
    """Validate the retained makepkg archive against the digest recorded at build time and index it.
    The digest is compared before any tool reads the archive; bsdtar is never started for a mismatch. bsdtar
    then reads the already-open, already-hashed descriptor and the archive is hashed again afterwards, so a
    path replacement cannot substitute another file and an in-place change is detected (a change that is
    reverted within that window is not)."""
    if not isinstance(recorded_sha256, str) or not SHA256.fullmatch(recorded_sha256):
        raise ProvenanceError('recorded_digest_invalid', 'lowercase 64-digit SHA-256 recorded at build time required')
    path = Path(package)
    if not path.is_absolute():
        raise ProvenanceError('package_path_invalid', 'absolute package path required')
    try:
        fd = _open_regular(path.resolve(strict=True))
    except ProvenanceError:
        raise
    except (OSError, RuntimeError):
        raise ProvenanceError('package_unreadable', path.name) from None
    try:
        if os.fstat(fd).st_size > MAX_ARCHIVE_BYTES:
            raise ProvenanceError('package_too_large', path.name)
        actual = _digest_fd(fd)
        if not hmac.compare_digest(actual, recorded_sha256):
            raise ProvenanceError('package_digest_mismatch', path.name)
        members = archive_members(fd, bsdtar=bsdtar, limit=tar_limit, timeout=timeout)
        if not hmac.compare_digest(_digest_fd(fd), recorded_sha256):
            raise ProvenanceError('package_changed', path.name)
    finally:
        os.close(fd)
    fields = _parse_pkginfo(_member_file(members, '.PKGINFO', 'pkginfo_missing'))
    buildinfo = _member_file(members, '.BUILDINFO', 'buildinfo_missing')
    library = _member_file(members, LIBRARY_MEMBER, 'library_member_missing')
    if not library:
        raise ProvenanceError('library_member_invalid', 'empty')
    for link, target in LIBRARY_LINKS:
        if members.get(link) != ('symlink', target):
            raise ProvenanceError('library_link_invalid', link)
    sdk_dirs, files = set(), []
    for name, (kind, data) in sorted(members.items()):
        match = SDK_MEMBER.fullmatch(name)
        if not match:
            continue
        sdk_dirs.add(match.group(1))
        rel = match.group(2)
        if kind == 'dir':
            if rel != '__pycache__':
                raise ProvenanceError('sdk_members_invalid', f'unexpected directory {rel}')
            continue
        if kind != 'file':
            raise ProvenanceError('member_type_invalid', f'{name} is {kind}')
        role = ('sdk_bytecode' if rel.startswith('__pycache__/') and rel.endswith('.pyc')
                else 'sdk_source' if '/' not in rel and rel.endswith('.py') else None)
        if role is None:
            raise ProvenanceError('sdk_members_invalid', f'unexpected SDK member {rel}')
        files.append((name, hashlib.sha256(data).hexdigest(), role))
    if len(sdk_dirs) != 1:
        raise ProvenanceError('sdk_members_invalid', f'{len(sdk_dirs)} SDK directories')
    sdk_dir = sdk_dirs.pop()
    present = {name.rsplit('/', 1)[-1] for name, _, role in files if role == 'sdk_source'}
    missing = [m for m in REQUIRED_SDK if m not in present]
    if missing:
        raise ProvenanceError('sdk_member_missing', ', '.join(missing))
    for entry in ENTRY_POINTS:
        files.append((entry, hashlib.sha256(_member_file(members, entry, 'entry_point_missing')).hexdigest(),
                      'entry_point'))
    init = members[f'{sdk_dir}/__init__.py'][1].decode('utf-8', 'replace')
    found = re.search(r"^__version__ = '([^']+)'$", init, re.M)
    upstream_version = PKGVER.fullmatch(fields['pkgver']).group(1)
    if not found or found.group(1) != upstream_version:
        raise ProvenanceError('sdk_version_mismatch',
                              f"SDK {found.group(1) if found else '<missing>'} vs package {fields['pkgver']}")
    verifier = next(d for n, d, _ in files if n == f'{sdk_dir}/provenance.py')
    return Reference(package_sha256=actual, archive_name=path.name, package_version=fields['pkgver'],
                     buildinfo_sha256=hashlib.sha256(buildinfo).hexdigest(),
                     library_sha256=hashlib.sha256(library).hexdigest(), sdk_dir=sdk_dir,
                     sdk_version=found.group(1), files=tuple(files), verifier_sha256=verifier)


# ---------------------------------------------------------------- installed system and mappings

def pacman_ownership(paths, *, pacman=PACMAN, timeout=TOOL_TIMEOUT):
    """(owner per path, installed version). pacman -Qo on a symlink reports the owner of the link itself,
    not of its target; the resolved-path equality check is what binds the default path to the library."""
    owners = run_bounded([pacman, '-Qoq', '--', *paths], limit=MAX_TOOL_OUTPUT, timeout=timeout)
    names = owners.decode('utf-8', 'replace').split()
    if len(names) != len(paths):
        raise ProvenanceError('owner_query_failed', 'unexpected pacman -Qo output')
    fields = run_bounded([pacman, '-Q', '--', PACKAGE], limit=MAX_TOOL_OUTPUT, timeout=timeout).split()
    if len(fields) != 2 or fields[0].decode() != PACKAGE:
        raise ProvenanceError('owner_query_failed', 'unexpected pacman -Q output')
    return names, fields[1].decode('utf-8', 'replace')


def read_maps():
    with open('/proc/self/maps', encoding='utf-8', errors='surrogateescape') as maps:
        return maps.read()


def parse_maps(text):
    """[(dev, inode, path, deleted)] for file-backed mappings. The path is everything after the fifth field
    (it may contain spaces); device is hex major:minor; the kernel marks a removed file ' (deleted)'."""
    entries = []
    for line in text.splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) < 5:
            raise ProvenanceError('maps_unparseable', 'short line')
        if len(parts) == 5:
            continue  # anonymous mapping
        try:
            major, minor = (int(x, 16) for x in parts[3].split(':'))
            inode = int(parts[4])
        except ValueError:
            raise ProvenanceError('maps_unparseable', 'device or inode') from None
        path = parts[5]
        deleted = path.endswith(' (deleted)')
        if deleted:
            path = path[:-len(' (deleted)')]
        if inode:
            entries.append((os.makedev(major, minor), inode, path, deleted))
    return entries


def mapping_problems(text, expected_path, dev, inode):
    """Reasons the mappings do not show exactly the verified library. Empty list means consistent."""
    try:
        entries = parse_maps(text)
    except ProvenanceError as exc:
        return [(exc.code, exc.detail)]
    relevant = [e for e in entries
                if (e[0], e[1]) == (dev, inode) or os.path.basename(e[2]).startswith(LIBRARY_PREFIX)]
    if not relevant:
        return [('mapping_missing', 'verified library is not mapped')]
    problems = []
    for e_dev, e_inode, path, deleted in relevant:
        if deleted:
            problems.append(('mapping_deleted', redact(path)))
        elif (e_dev, e_inode) != (dev, inode):
            problems.append(('mapping_conflict', redact(path)))
        elif path != expected_path:
            problems.append(('mapping_path_mismatch', redact(path)))
    return sorted(set(problems))


def _rooted(root, absolute):
    return str(Path(root) / absolute.lstrip('/')) if root != '/' else absolute


class AcceptanceCheck:
    """One acceptance run: preload -> (native load) -> postload -> before_open -> (adapter) -> after_close.

    Construct with from_package(); a supplied reference that fails is a failed acceptance run, never a
    development run. root, ownership and maps are unit-test seams, not command-line options."""

    def __init__(self, reference, *, library=DEFAULT_LIBRARY, environment=None, root='/',
                 ownership=pacman_ownership, maps=read_maps, running_sdk_root=None, loaded_files=(),
                 reference_error=None, recorded_sha256=None, expected_fingerprint=None):
        self.reference, self.library, self.environment, self.root = reference, library, environment, root
        # An additional constraint from the parent's own validated check (bench continuity). It can only make
        # the check stricter; package digest, hashes and ownership are still verified independently.
        self.expected_fingerprint = expected_fingerprint
        self.ownership, self.maps, self.running_sdk_root = ownership, maps, running_sdk_root
        self.loaded_files, self.reference_error = tuple(loaded_files), reference_error
        self.recorded_sha256 = reference.package_sha256 if reference else recorded_sha256
        self.reasons, self.checkpoints = [], []
        self.resolved = self.observed = self.fingerprint = None

    @classmethod
    def from_package(cls, package, recorded_sha256, *, bsdtar=None, **kwargs):
        try:
            return cls(build_reference(package, recorded_sha256, bsdtar=bsdtar), **kwargs)
        except ProvenanceError as exc:
            digest = recorded_sha256 if isinstance(recorded_sha256, str) and SHA256.fullmatch(recorded_sha256) else None
            return cls(None, reference_error=exc, recorded_sha256=digest, **kwargs)

    # -- stages
    def _finish(self, stage, problems):
        for code, detail in problems:
            self.reasons.append({'stage': stage, 'code': code, 'detail': redact(str(detail))})
        self.checkpoints.append({'stage': stage, 'ok': not problems})
        return not problems

    def preload(self):
        """Everything that can be checked before any native code is loaded. False means: do not load."""
        problems = []
        env = self.environment
        if not isinstance(env, dict) or env.get('eligible') is not True:
            detail = '; '.join(env.get('reasons', [])) if isinstance(env, dict) else 'not evaluated'
            problems.append(('environment_ineligible', detail))
        ref = self.reference
        if ref is None:
            err = self.reference_error
            problems.append((err.code, err.detail) if err else ('reference_missing', 'no package reference'))
        if self.library != DEFAULT_LIBRARY:
            problems.append(('library_override', 'only the package-owned default library is eligible'))
        expected_path = _rooted(self.root, '/' + LIBRARY_MEMBER)
        try:
            self.resolved, self.observed, self.fingerprint = snapshot(_rooted(self.root, self.library))
            if self.resolved != expected_path:
                problems.append(('library_path_unexpected', self.resolved))
        except ProvenanceError as exc:
            problems.append(('library_unavailable', exc.detail or exc.code))
        problems += self._expected_fingerprint_problems(self.fingerprint)
        if ref is not None:
            if self.observed is not None and not hmac.compare_digest(self.observed, ref.library_sha256):
                problems.append(('library_hash_mismatch', 'installed library differs from the package member'))
            problems += self._sdk_problems(ref)
            problems += self._ownership_problems(ref)
        return self._finish('preload', problems)

    def _sdk_problems(self, ref):
        problems, expected = [], set()
        for member, digest, role in ref.files:
            path = _rooted(self.root, '/' + member)
            expected.add(path)
            try:
                _, sha, _ = snapshot(path)
            except ProvenanceError as exc:
                problems.append((f'{role}_missing', f'/{member}: {exc.code}'))
                continue
            if not hmac.compare_digest(sha, digest):
                problems.append((f'{role}_modified', '/' + member))
        sdk_dir = _rooted(self.root, '/' + ref.sdk_dir)
        for top, dirs, names in os.walk(sdk_dir, followlinks=False):
            for d in list(dirs):
                full = os.path.join(top, d)
                if os.path.islink(full) or os.path.relpath(full, sdk_dir) != '__pycache__':
                    problems.append(('unexpected_module_artifact', full))
                    dirs.remove(d)
            for n in names:
                full = os.path.join(top, n)
                if full not in expected:
                    executable = os.path.islink(full) or n.endswith(EXECUTABLE_SUFFIXES)
                    problems.append(('unexpected_module_artifact' if executable else 'unexpected_file', full))
        if self.running_sdk_root is not None:
            want = os.path.dirname(sdk_dir)
            if os.path.realpath(self.running_sdk_root) != want:
                problems.append(('running_sdk_unverified', 'running SDK is not the verified installed copy'))
            for loaded in self.loaded_files:
                if os.path.realpath(loaded) not in expected:
                    problems.append(('running_module_unverified', loaded))
        return problems

    def _ownership_problems(self, ref):
        paths = [self.resolved or _rooted(self.root, '/' + LIBRARY_MEMBER), _rooted(self.root, DEFAULT_LIBRARY),
                 _rooted(self.root, f'/{ref.sdk_dir}/__init__.py')] + \
                [_rooted(self.root, '/' + m) for m, _, role in ref.files if role == 'entry_point']
        try:
            owners, version = self.ownership(paths)
        except ProvenanceError as exc:
            return [('owner_query_failed', exc.detail or exc.code)]
        problems = []
        if any(owner != PACKAGE for owner in owners):
            problems.append(('owner_mismatch', 'a verified path is not owned by ' + PACKAGE))
        if version != ref.package_version:
            problems.append(('installed_version_mismatch', f'{version} installed, {ref.package_version} pinned'))
        return problems

    def _expected_fingerprint_problems(self, fingerprint):
        expected = self.expected_fingerprint
        if expected is None:
            return []
        if not fingerprint_valid(expected):
            return [('expected_fingerprint_invalid', 'malformed expected library fingerprint')]
        if fingerprint is None or tuple(fingerprint) != tuple(expected):
            return [('library_fingerprint_changed', 'library differs from the fingerprint the parent verified')]
        return []

    def _identity_problems(self, mapped):
        if self.fingerprint is None:
            return [('preload_not_verified', 'no verified library')]
        problems = []
        try:
            resolved, sha, fingerprint = snapshot(_rooted(self.root, self.library))
            if (resolved, sha, fingerprint) != (self.resolved, self.observed, self.fingerprint):
                problems.append(('library_changed', 'path, content or metadata changed since preload'))
            problems += self._expected_fingerprint_problems(fingerprint)
        except ProvenanceError as exc:
            problems.append(('library_changed', exc.code))
        if mapped:
            try:
                text = self.maps()
            except OSError as exc:
                return problems + [('maps_unavailable', exc.strerror or str(exc))]
            problems += mapping_problems(text, self.resolved, self.fingerprint[0], self.fingerprint[1])
        return problems

    def fingerprint_list(self):
        """The verified fingerprint as JSON-ready [dev, inode, size, mtime_ns, ctime_ns], or None."""
        return list(self.fingerprint) if self.fingerprint is not None else None

    def file_unchanged(self):
        """Parent-side continuity check between bench cycles: no native load involved."""
        problems = self._identity_problems(mapped=False)
        return self._finish('between_cycles', problems) if problems else True

    def postload(self):
        """After Driver(): False means do not open the adapter."""
        return self._finish('postload', self._identity_problems(mapped=True))

    def before_open(self):
        return self._finish('before_open', self._identity_problems(mapped=True))

    def after_close(self):
        """A failure here makes the run an acceptance failure even though the operations completed."""
        return self._finish('after_close', self._identity_problems(mapped=True))

    # -- verdict
    def eligible(self, required=STAGES[:2]):
        done = {c['stage'] for c in self.checkpoints}
        return (self.reference is not None and not self.reasons and all(c['ok'] for c in self.checkpoints)
                and set(required) <= done)

    def report(self, required=STAGES[:2]):
        ref = self.reference
        fp = self.fingerprint
        return {
            'mode': 'acceptance', 'eligible': self.eligible(required), 'required_stages': list(required),
            'checkpoints': list(self.checkpoints), 'reasons': list(self.reasons),
            'recorded_package_sha256': self.recorded_sha256,
            'package': ref.summary() if ref else None,
            'library': {'requested': redact(self.library), 'resolved': redact(self.resolved),
                        'expected_sha256': ref.library_sha256 if ref else None, 'observed_sha256': self.observed,
                        'fingerprint': None if fp is None else {
                            'device': f'{os.major(fp[0])}:{os.minor(fp[0])}', 'inode': fp[1], 'size': fp[2],
                            'mtime_ns': fp[3], 'ctime_ns': fp[4]}},
            'limitations': list(LIMITATIONS),
        }


def development_report(reason='no trusted package reference supplied'):
    """Inspection without a reference: allowed, always labelled ineligible for formal acceptance."""
    return {'mode': 'development', 'eligible': False,
            'reasons': [{'stage': 'preload', 'code': 'no_package_reference', 'detail': reason}],
            'limitations': list(LIMITATIONS)}


def fingerprint_valid(value):
    """[dev, inode, size, mtime_ns, ctime_ns] of plain non-negative ints (bool is rejected)."""
    return (isinstance(value, (list, tuple)) and len(value) == 5
            and all(type(v) is int and v >= 0 for v in value) and value[1] > 0)


_FINGERPRINT_FIELDS = (('device', str), ('inode', int), ('size', int), ('mtime_ns', int), ('ctime_ns', int))
_REPORT_FIELDS = ('mode', 'eligible', 'required_stages', 'checkpoints', 'reasons', 'recorded_package_sha256',
                  'package', 'library', 'limitations')


def validate_report(report, reference, required, *, expected_resolved=None, expected_fingerprint=None):
    """Strict parent-side check of a worker's provenance report against the parent's own reference.

    Returns a list of problems; empty means structurally valid, consistent with the reference (and with the
    parent's resolved path and fingerprint when given) and eligible. Never raises on malformed input."""
    try:
        return _validate_report(report, reference, tuple(required), expected_resolved, expected_fingerprint)
    except Exception as exc:  # malformed values of unexpected types must not escape as uncontrolled errors
        return [f'worker provenance report malformed ({type(exc).__name__})']


def _validate_report(report, reference, required, expected_resolved, expected_fingerprint):
    if not isinstance(report, dict):
        return ['worker provenance report missing or not an object']
    missing = [k for k in _REPORT_FIELDS if k not in report]
    if missing:
        return ['worker provenance report lacks: ' + ', '.join(missing)]
    problems = []
    if report['mode'] != 'acceptance':
        problems.append('worker did not run in acceptance mode')
    if type(report['eligible']) is not bool:
        problems.append('worker eligibility is not a boolean')
    elif not report['eligible']:
        problems.append('worker verification not eligible')
    if report['required_stages'] != list(required):
        problems.append('worker required stages differ from the parent')
    if report['recorded_package_sha256'] != reference.package_sha256:
        problems.append('worker used a different recorded package digest')
    package = report['package']
    if not isinstance(package, dict):
        problems.append('worker package summary missing')
    else:
        want = reference.summary()
        for key in ('recorded_package_sha256', 'name', 'version', 'arch', 'library_sha256', 'buildinfo_sha256'):
            if package.get(key) != want[key]:
                problems.append(f'worker package {key} differs from the parent reference')
    library = report['library']
    if not isinstance(library, dict):
        return problems + ['worker library section missing']
    if library.get('expected_sha256') != reference.library_sha256:
        problems.append('worker expected library hash differs from the parent reference')
    if library.get('observed_sha256') != reference.library_sha256:
        problems.append('worker observed library hash differs from the reference')
    if not isinstance(library.get('resolved'), str) or not library['resolved']:
        problems.append('worker resolved library path missing')
    elif expected_resolved is not None and library['resolved'] != expected_resolved:
        problems.append('worker resolved library path differs from the parent')
    fp = library.get('fingerprint')
    if not isinstance(fp, dict) or set(fp) != {k for k, _ in _FINGERPRINT_FIELDS} or any(
            type(fp[k]) is not t for k, t in _FINGERPRINT_FIELDS) or any(
            fp[k] < 0 for k, t in _FINGERPRINT_FIELDS if t is int) or not re.fullmatch(r'[0-9]+:[0-9]+', fp['device']):
        problems.append('worker library fingerprint missing or malformed')
    elif expected_fingerprint is not None:
        dev, inode, size, mtime, ctime = expected_fingerprint
        if (fp['device'], fp['inode'], fp['size'], fp['mtime_ns'], fp['ctime_ns']) != (
                f'{os.major(dev)}:{os.minor(dev)}', inode, size, mtime, ctime):
            problems.append('worker library fingerprint differs from the parent-verified fingerprint')
    checkpoints = report['checkpoints']
    if not isinstance(checkpoints, list) or not all(
            isinstance(c, dict) and set(c) == {'stage', 'ok'} and isinstance(c['stage'], str)
            and type(c['ok']) is bool for c in checkpoints):
        return problems + ['worker checkpoints malformed']
    stages = [c['stage'] for c in checkpoints]
    if len(stages) != len(set(stages)):
        problems.append('worker checkpoints contain duplicates')
    if any(stage not in STAGES for stage in stages):
        problems.append('worker checkpoints contain an unknown stage')
    elif stages != sorted(stages, key=STAGES.index):
        problems.append('worker checkpoints out of order')
    for stage in required:
        if stage not in stages:
            problems.append(f'worker checkpoint {stage} missing')
    if any(not c['ok'] for c in checkpoints):
        problems.append('a worker checkpoint failed')
    reasons = report['reasons']
    if not isinstance(reasons, list) or not all(isinstance(r, dict) and isinstance(r.get('code'), str)
                                                for r in reasons):
        problems.append('worker reasons malformed')
    elif report['eligible'] is True and (reasons or any(not c['ok'] for c in checkpoints)
                                         or any(stage not in stages for stage in required)):
        problems.append('worker report claims eligibility that contradicts its reasons or checkpoints')
    elif report['eligible'] is False and not reasons:
        problems.append('worker report is ineligible without any reason')
    return problems


# ---------------------------------------------------------------- standalone independent check

def main(argv=None):
    p = argparse.ArgumentParser(description='Offline FU-1 check of the installed package against the retained '
                                            'makepkg archive. Run with python3 -I from the reviewed Git checkout. '
                                            'Exit: 0 verified, 1 failed, 2 usage, 3 internal error.')
    p.add_argument('--package', required=True, help='absolute path of the retained makepkg archive')
    p.add_argument('--package-sha256', required=True, help='digest recorded at build time')
    p.add_argument('--library', default=DEFAULT_LIBRARY)
    args = p.parse_args(argv)
    try:
        check = AcceptanceCheck.from_package(args.package, args.package_sha256, library=args.library,
                                             environment=environment_status())
        check.preload()
        if check.reference is not None:
            # Ties the archive to the reviewed source: the package must carry this exact verifier.
            with open(os.path.realpath(__file__), 'rb') as own:
                own_sha = hashlib.sha256(own.read()).hexdigest()
            if not hmac.compare_digest(own_sha, check.reference.verifier_sha256):
                check.reasons.append({'stage': 'preload', 'code': 'verifier_source_mismatch',
                                      'detail': 'package provenance.py differs from the running verifier'})
        report = check.report(required=('preload',))
        report['standalone'] = True
        print(json.dumps(report, indent=2))
        return 0 if report['eligible'] else 1
    except Exception as exc:  # never a traceback or ambiguous status
        print(json.dumps({'mode': 'acceptance', 'eligible': False, 'standalone': True,
                          'internal_error': redact(f'{type(exc).__name__}: {exc}')}, indent=2))
        return 3


if __name__ == '__main__':
    sys.exit(main())
