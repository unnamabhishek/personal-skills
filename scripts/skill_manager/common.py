"""Small filesystem and Git primitives shared by command workflows."""
from __future__ import annotations

import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile
import re
from urllib.parse import urlsplit


class Problem(ValueError):
    """An actionable failure which must not be silently bypassed."""


def read_json(path, default=None):
    if not Path(path).exists() and default is not None:
        return default
    return json.loads(Path(path).read_text())


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def relative(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or '..' in path.parts or '\\' in value or '\x00' in value:
        raise Problem(f'Unsafe relative path: {value!r}')
    return path


def inside(root, value):
    relative(value)
    path = Path(root) / value
    if not path.resolve().is_relative_to(Path(root).resolve()):
        raise Problem(f'Path escapes its package: {value}')
    return path


def git(repo, *args, check=True, binary=False, input=None):
    try:
        result = subprocess.run(['git', '-C', str(repo), *args], input=input,
                                capture_output=True, text=not binary, timeout=120)
    except subprocess.TimeoutExpired as error:
        raise Problem(f'git {args[0]} timed out; retry when the remote is available') from error
    if check and result.returncode:
        error = result.stderr.decode(errors='replace') if binary else result.stderr
        raise Problem(error.strip() or f'git {args[0]} failed')
    return result.stdout if check else result


def ref_name(value):
    if not value or value.startswith('-') or git(Path.cwd(), 'check-ref-format', '--branch', value, check=False).returncode:
        raise Problem(f'Invalid branch/ref name: {value}')
    return value


def snapshot(root):
    """Record files, executable bits, and safe symlinks; ignore only generated state."""
    root = Path(root)
    result = {}
    if not root.is_dir():
        return result
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root)
        if any(p in {'.git', '__pycache__', '.pytest_cache', '.DS_Store'} for p in rel.parts):
            continue
        if path.suffix in {'.pyc', '.pyo'}:
            continue
        if path.is_symlink():
            target = os.readlink(path)
            if not path.resolve().is_relative_to(root.resolve()) or not path.exists() or path.resolve().is_dir():
                raise Problem(f'External, broken, or directory symlink cannot be packaged: {path}')
            mode, data = '120000', target.encode()
        elif path.is_file():
            mode = '100755' if path.stat().st_mode & 0o111 else '100644'
            data = path.read_bytes()
        else:
            continue
        result[rel.as_posix()] = {'mode': mode, 'data': base64.b64encode(data).decode()}
    return result


def materialize(root, files):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    for name, record in files.items():
        relative(name)
        if record['mode'] not in {'100644', '100755', '120000'}:
            raise Problem(f'Unsupported mode: {name}')
        path = inside(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = base64.b64decode(record['data'], validate=True)
        if record['mode'] == '120000':
            target = data.decode()
            if Path(target).is_absolute() or not (path.parent / target).resolve().is_relative_to(root.resolve()):
                raise Problem(f'Unsafe symlink: {name}')
            path.symlink_to(target)
        else:
            path.write_bytes(data)
            path.chmod(0o755 if record['mode'] == '100755' else 0o644)
    snapshot(root)  # Validate links after all files exist.


def git_files(repo, revision, prefix):
    """Read a package from Git without running hooks, checkout filters, or scripts."""
    relative(prefix)
    rows = git(repo, 'ls-tree', '-r', '-z', revision, '--', prefix, binary=True).split(b'\0')
    files = {}
    for row in rows:
        if not row:
            continue
        meta, raw_path = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        if kind != 'blob':
            raise Problem('Submodules are not portable skill payloads')
        path = raw_path.decode()
        name = path[len(prefix.rstrip('/')) + 1:]
        relative(name)
        data = git(repo, 'cat-file', 'blob', oid, binary=True)
        files[name] = {'mode': mode, 'data': base64.b64encode(data).decode()}
    return files


def replace_package(target, files):
    """Stage all bytes before a rollback-capable directory replacement."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.skill-stage-', dir=target.parent) as temporary:
        stage = Path(temporary) / 'new'
        materialize(stage, files)
        previous = Path(temporary) / 'previous'
        existed = target.exists()
        if existed:
            target.rename(previous)
        try:
            stage.rename(target)
        except Exception:
            if existed:
                previous.rename(target)
            raise


@contextmanager
def locked(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'operation.lock').open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem('Another skill-management operation is running') from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def source_url(value, allow_local=False):
    if allow_local and Path(value).is_absolute():
        return value
    parts = urlsplit(value)
    if parts.scheme != 'https' or not parts.netloc or parts.username or parts.password or parts.query or parts.fragment:
        raise Problem('Upstream source must be an HTTPS repository URL without credentials')
    return value


def fetch_source(source, cache, allow_local=False, revision=None):
    url = source_url(source['repository_url'], allow_local)
    cache = Path(cache) / digest(url)
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        cache.mkdir()
        git(cache, 'init', '--bare', '-q')
    ref = revision or source.get('ref', 'HEAD')
    if ref.startswith('-') or not ref or any(c.isspace() for c in ref):
        raise Problem('Invalid upstream ref')
    git(cache, '-c', 'protocol.file.allow=' + ('always' if allow_local else 'never'),
        'fetch', '--no-tags', '--', url, ref)
    commit = git(cache, 'rev-parse', 'FETCH_HEAD^{commit}').strip()
    path = source['skill_path'].strip('/')
    if path == '.':
        # git_files expects a package prefix. Root skills use ls-tree with '.' and explicit paths.
        files = {}
        for row in git(cache, 'ls-tree', '-r', '-z', commit, binary=True).split(b'\0'):
            if row:
                meta, name = row.split(b'\t', 1)
                mode, kind, oid = meta.decode().split()
                if kind != 'blob':
                    raise Problem('Submodules are not supported')
                files[name.decode()] = {'mode': mode, 'data': base64.b64encode(git(cache, 'cat-file', 'blob', oid, binary=True)).decode()}
    else:
        files = git_files(cache, commit, path)
    if 'SKILL.md' not in files:
        raise Problem(f'Upstream skill path has no SKILL.md: {source["skill_path"]}')
    return commit, files
