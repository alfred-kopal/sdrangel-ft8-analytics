#!/usr/bin/env python3
"""SDRangel Build Manager: isolated, pinned builds; never deploys."""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

HOME = Path(__file__).resolve().parent
DEFAULT = '8.3.0-local004'
VERSION = '2.1.1'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def git(repo, *args):
    return sp.check_output(['git', '-C', str(repo), *args], stderr=sp.PIPE).decode().strip()


def run(args, cwd=None, env=None):
    sp.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + '\n')


def plugin_inventory(prefix):
    return sorted(str(p.relative_to(prefix)) for p in prefix.rglob('*.so')
                  if any(x in ('plugins', 'pluginssrv') for x in p.relative_to(prefix).parts))


def normalized_plugins(prefix):
    return sorted('/'.join(Path(p).parts[-2:]) for p in plugin_inventory(prefix))


def clean_env():
    env = os.environ.copy()
    for key in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'DESTDIR', 'CMAKE_BUILD_PARALLEL_LEVEL'):
        env.pop(key, None)
    return env


def gitlinks(repo, commit):
    links = {}
    for line in git(repo, 'ls-tree', '-r', commit).splitlines():
        if line.startswith('160000 '):
            info, path = line.split('\t', 1)
            links[path] = info.split()[2]
    require(not (set(links) - {'external/windows'}),
            f'Unsupported submodules: {sorted(set(links) - {"external/windows"})}')
    require(sys.platform.startswith('linux') or not links,
            'Windows submodule omission is Linux-only')
    return links


def verify_submodules(source, manifest):
    expected = manifest.get('uninitialized_submodules', {})
    require(gitlinks(source, 'HEAD') == expected, 'Submodule revision mismatch')
    status = git(source, 'submodule', 'status', '--recursive').splitlines()
    require(len(status) == len(expected), 'Unexpected submodule status')
    for path, commit in expected.items():
        require(f'-{commit} {path}' in status,
                f'Submodule must remain uninitialized: {path}')
        directory = source / path
        require(not directory.is_symlink() and
                (not directory.exists() or
                 (directory.is_dir() and not any(directory.iterdir()))),
                f'Unexpected submodule content: {path}')


def clone_patched(profile, target, manifest):
    require(not target.exists(), f'Target exists: {target}')
    run(['git', 'clone', '--local', '--no-hardlinks', '--no-checkout', profile / 'base.git', target])
    try:
        run(['git', '-C', target, 'checkout', '--detach', manifest['commit']])
        run(['git', '-C', target, 'remote', 'remove', 'origin'])
        verify_submodules(target, manifest)
        require(not git(target, 'status', '--porcelain', '--untracked-files=all'), 'Baseline is not clean')
        for item in manifest['patches']:
            patch = profile / 'patches' / item['file']
            require(patch.is_file() and not patch.is_symlink() and sha(patch) == item['sha256'], f'Patch checksum: {patch}')
            run(['git', '-C', target, 'apply', '--index', '--check', patch])
            run(['git', '-C', target, 'apply', '--index', patch])
            print(f"PATCH {item['file']}: PASS", flush=True)
        tree = git(target, 'write-tree')
        require(not manifest.get('patched_tree') or tree == manifest['patched_tree'], 'Patched tree differs from manifest')
        return tree
    except BaseException:
        # Only a newly created isolated source tree is removed, never a pre-existing tree.
        shutil.rmtree(target)
        raise


def profile_path(name):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,80}', name), 'Invalid profile name')
    p = HOME / 'profiles' / name
    require(not p.is_symlink(), 'Profile symlinks are not permitted')
    return p


def load(name):
    profile = profile_path(name)
    mf = profile / 'manifest.json'
    manifest = json.loads(mf.read_text())
    require(manifest['format'] == 1 and manifest['profile'] == name, 'Invalid manifest')
    require(git(profile / 'base.git', 'rev-parse', 'HEAD') == manifest['commit'], 'Base commit changed')
    require(gitlinks(profile / 'base.git', manifest['commit']) == manifest.get('uninitialized_submodules', {}), 'Base submodule revision mismatch')
    for item in manifest['patches']:
        require(Path(item['file']).name == item['file'], 'Invalid patch path')
        p = profile / 'patches' / item['file']
        require(p.is_file() and not p.is_symlink() and sha(p) == item['sha256'], f'Patch checksum mismatch: {p.name}')
    require(not any(x.startswith('-DCMAKE_INSTALL_PREFIX') for x in manifest['cmake_options']), 'Install prefix must be managed by V2')
    return profile, manifest, sha(mf)


def workspace(name, digest):
    root = HOME / 'work' / (name + '-' + digest[:16])
    require(not root.is_symlink(), 'Workspace symlink refused')
    return root


def verify_source(source, manifest):
    require(source.is_dir() and not source.is_symlink(), 'Missing or unsafe source')
    require(git(source, 'rev-parse', 'HEAD') == manifest['commit'], 'Source HEAD changed')
    verify_submodules(source, manifest)
    require(git(source, 'write-tree') == manifest['patched_tree'], 'Source index changed')
    require(sp.run(['git', '-C', str(source), 'diff', '--quiet', '--']).returncode == 0, 'Source working tree changed')
    require(not git(source, 'ls-files', '--others', '--exclude-standard'), 'Unexpected untracked source files')


def prepare(profile, manifest, root):
    root.mkdir(parents=True, exist_ok=True)
    source = root / 'source'
    if not source.exists():
        clone_patched(profile, source, manifest)
    verify_source(source, manifest)
    print(f'SOURCE VERIFIED: {source}', flush=True)
    return source


def logged(args, log, env=None):
    print(f'LOG: {log}', flush=True)
    started = time.monotonic()
    with log.open('w') as f:
        f.write('COMMAND: ' + repr([str(x) for x in args]) + '\n')
        f.flush()
        p = sp.Popen([str(x) for x in args], stdout=sp.PIPE, stderr=sp.STDOUT,
                     text=True, errors='replace', env=env)
        try:
            for line in p.stdout:
                print(line, end='', flush=True)
                f.write(line)
            rc = p.wait()
        except BaseException:
            p.terminate()
            p.wait()
            raise
        f.write(f'\nEXIT={rc} DURATION={time.monotonic()-started:.2f}s\n')
    require(rc == 0, f'Command failed ({rc}): {log}')
    print(f'PASS ({time.monotonic()-started:.2f} s)', flush=True)


def stamp():
    return dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')


def resolve_cmake_options(manifest, install):
    """Resolve the installation directory for the isolated build."""
    options = []
    for option in manifest['cmake_options']:
        require('@DEPENDENCIES@' not in option,
                'Unresolved dependency directory in profile')
        value = option.replace('@INSTALL@', str(install))
        require('@INSTALL@' not in value,
                'Unresolved installation directory')
        options.append(value)
    return options


def build(profile, manifest, root, jobs):
    source = prepare(profile, manifest, root)
    b = root / 'build'
    install = root / 'install'
    logs = root / 'logs'
    logs.mkdir(exist_ok=True)
    require(not b.is_symlink() and not install.is_symlink(), 'Unsafe build/install path')
    require(not install.exists(), 'Already installed; create a new profile for a different build')
    success = root / 'build-success.json'
    success.unlink(missing_ok=True)
    env = clean_env()
    args = ['cmake', '-S', source, '-B', b, '-G', manifest['generator'],
            *resolve_cmake_options(manifest, install), '-DCMAKE_INSTALL_PREFIX=' + str(install)]
    logged(args, logs / f'configure-{stamp()}.log', env)
    verify_source(source, manifest)
    cache = (b / 'CMakeCache.txt').read_text()
    require(f'CMAKE_INSTALL_PREFIX:PATH={install}\n' in cache, 'Wrong install prefix')
    require(f'CMAKE_HOME_DIRECTORY:INTERNAL={source}\n' in cache, 'Wrong CMake source')
    logged(['nice', '-n', '10', 'ionice', '-c', '3', 'cmake', '--build', b, '--parallel', str(jobs)],
           logs / f'build-{stamp()}.log', env)
    verify_source(source, manifest)
    write_json(success, {'manifest_sha256': sha(profile / 'manifest.json'), 'cache_sha256': sha(b / 'CMakeCache.txt')})
    print('FULL BUILD: PASS')


def is_internal_library(name):
    """Identify SDRangel libraries by SONAME."""
    import re

    if re.fullmatch(r'libsdrplay_api\.so(?:\.\d+)*', name):
        return False

    return name.startswith(('libsdr', 'libswagger'))


def installed_check(prefix, manifest, logs):
    libraries = list(prefix.rglob('libsdrbase.so'))
    require(len(libraries) == 1, 'Expected one Core library')
    lib = libraries[0].parent
    artifacts = [prefix / 'bin/sdrangel', libraries[0],
                 lib / 'plugins/libdemodft8.so', lib / 'plugins/libinputsdrplayv3.so']
    require(all(p.is_file() for p in artifacts), 'Required artifacts missing')
    inventory = normalized_plugins(prefix)
    expected = manifest.get('expected_plugins')
    if expected is not None:
        missing = sorted(set(expected)-set(inventory))
        extra = sorted(set(inventory)-set(expected))
        require(inventory == expected, f'Plugin mismatch: missing={missing}, extra={extra}')
    env = clean_env()
    env['LD_LIBRARY_PATH'] = ':'.join([str(lib), *manifest['runtime_library_dirs']])
    for p in artifacts:
        out = sp.check_output(['ldd', '-r', str(p)], env=env, stderr=sp.STDOUT, text=True)
        (logs / f'dependencies-{p.name}-{stamp()}.log').write_text(out)
        require('not found' not in out and 'undefined symbol:' not in out, f'Unresolved dependency: {p.name}')
        for line in out.splitlines():
            name, sep, target = line.partition('=>')
            if sep and target.lstrip().startswith('/') and is_internal_library(name.strip()):
                resolved = Path(target.strip().rsplit(' (0x', 1)[0]).resolve()
                require(resolved.is_relative_to(prefix.resolve()), f'Foreign SDRangel library: {resolved}')
        print(f'{p.relative_to(prefix)}: SHA256 {sha(p)}')
    if manifest.get('require_origin_symbols'):
        symbols = sp.check_output(['nm', '-D', '-C', '--defined-only', str(libraries[0])], text=True)
        for name in ('registerSource','unregisterSource','suppressArchiving','current'):
            require(f'SampleOriginContext::{name}(' in symbols, f'Missing symbol: {name}')
    print(f'Plugin inventory: {len(inventory)} (GUI and server)')
    return {str(p.relative_to(prefix)): sha(p) for p in artifacts}


def install(profile, manifest, root):
    verify_source(root / 'source', manifest)
    b = root / 'build'
    prefix = root / 'install'
    require(not prefix.exists() and not prefix.is_symlink(), 'Installation already exists; refusing overwrite')
    success = json.loads((root / 'build-success.json').read_text())
    require(success['manifest_sha256'] == sha(profile / 'manifest.json') and success['cache_sha256'] == sha(b / 'CMakeCache.txt'), 'Build or configuration differs from success marker')
    logs = root / 'logs'
    with tempfile.TemporaryDirectory(prefix='destdir-', dir=root) as tmp:
        staging = Path(tmp)
        env = clean_env()
        env['DESTDIR'] = tmp
        logged(['cmake', '--install', b, '--prefix', prefix], logs / f'install-{stamp()}.log', env)
        payload = staging / prefix.relative_to('/')
        require(payload.is_dir(), 'Missing DESTDIR payload')
        require(not any((p.is_file() or p.is_symlink()) and not p.is_relative_to(payload) for p in staging.rglob('*')), 'File outside installation prefix')
        # The link paths were generated for the final isolated prefix.
        os.rename(payload, prefix)
        try:
            artifacts = installed_check(prefix, manifest, logs)
            write_json(root / 'install-success.json', {'manifest_sha256': sha(profile / 'manifest.json'), 'artifacts': artifacts})
        except BaseException:
            # Keep a failed candidate for diagnostics, outside the intended install prefix.
            os.rename(prefix, root / ('install-failed-' + stamp()))
            raise
    print(f'ISOLATED INSTALLATION: PASS\n{prefix}')


def register_profile(destination, repo, commit, patches, manifest, reference=None):
    require(not destination.exists(), f'Profile already exists: {destination}')
    manifest['uninitialized_submodules'] = gitlinks(repo, commit)
    if reference is not None:
        verify_submodules(reference, manifest)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.profile-', dir=destination.parent))
    try:
        run(['git', 'clone', '--bare', '--local', '--no-hardlinks', repo, temp / 'base.git'])
        run(['git', '-C', temp / 'base.git', 'update-ref', 'refs/heads/build01-base', commit])
        run(['git', '-C', temp / 'base.git', 'symbolic-ref', 'HEAD', 'refs/heads/build01-base'])
        (temp / 'patches').mkdir()
        manifest['patches'] = []
        for i, (path, expected) in enumerate(patches, 1):
            require(path.is_file() and sha(path) == expected, f'Original patch checksum mismatch: {path}')
            filename = f'{i:02d}-{path.name}'
            shutil.copyfile(path, temp / 'patches' / filename)
            require(sha(temp / 'patches' / filename) == expected, 'Patch copy mismatch')
            manifest['patches'].append({'file': filename, 'sha256': expected})
        validation = temp / 'validation-source'
        manifest['patched_tree'] = clone_patched(temp, validation, manifest)
        verify_source(validation, manifest)
        if reference is not None:
            require(git(reference, 'rev-parse', 'HEAD') == commit, 'Reference commit mismatch')
            changed = set(git(validation, 'diff', '--cached', '--name-only').splitlines())
            actual = set(git(reference, 'diff', 'HEAD', '--name-only').splitlines())
            actual.update(git(reference, 'ls-files', '--others', '--exclude-standard').splitlines())
            require(changed == actual, f'Reference changed files differ: {sorted(changed ^ actual)}')
            for name in sorted(changed):
                p, q = validation / name, reference / name
                require(p.is_file() and q.is_file() and sha(p) == sha(q), f'Reference content mismatch: {name}')
            print(f'PRODUCTIVE CANDIDATE SOURCE: {len(changed)} changed files byte-identical')
        shutil.rmtree(validation)
        write_json(temp / 'manifest.json', manifest)
        os.rename(temp, destination)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    print(f'PROFILE REGISTERED: {destination}')


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.replace(
            'SDRangel Build Manager:',
            f'SDRangel Build Manager V{VERSION}:'
        )
    )
    parser.add_argument('--profile', default=DEFAULT)
    parser.add_argument('--jobs', type=int, default=8)
    subs = parser.add_subparsers(dest='action', required=True)
    for action in ('status', 'prepare', 'build', 'install', 'all'):
        subs.add_parser(action)
    reg = subs.add_parser('register', help='Register an explicit new source revision and patch series')
    reg.add_argument('--repo', required=True, type=Path)
    reg.add_argument('--ref', required=True)
    reg.add_argument('--release', required=True)
    reg.add_argument('--patch', action='append', type=Path, default=[])
    reg.add_argument('--no-patches', action='store_true')
    reg.add_argument('--allow-plugin-change', action='store_true')
    args = parser.parse_args()
    require(1 <= args.jobs <= (os.cpu_count() or 1), 'Invalid parallel job count')
    with (HOME / '.manager.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == 'register':
            require(args.profile != DEFAULT, 'Specify an explicit new profile name')
            require(bool(args.patch) != args.no_patches, 'Specify ordered --patch arguments or --no-patches explicitly')
            _, base, _ = load(DEFAULT)
            repo = args.repo.resolve(strict=True)
            require(not git(repo, 'rev-parse', '--is-bare-repository') == 'true', 'Provide a local source checkout')
            commit = git(repo, 'rev-parse', '--verify', args.ref + '^{commit}')
            manifest = {k: base[k] for k in ('format','generator','cmake_options','runtime_library_dirs','expected_plugins')}
            manifest.update(profile=args.profile, release=args.release, commit=commit, require_origin_symbols=False)
            if args.allow_plugin_change:
                manifest['expected_plugins'] = None
            patches = [(p.resolve(strict=True), sha(p)) for p in args.patch]
            register_profile(profile_path(args.profile), repo, commit, patches, manifest)
            return
        profile, manifest, digest = load(args.profile)
        root = workspace(args.profile, digest)
        print(f'Build Manager {VERSION} | {args.profile} | {manifest["commit"]}\nWorkspace: {root}')
        if args.action == 'status':
            print(f'Patches verified: {len(manifest["patches"])}')
            for path, commit in manifest.get('uninitialized_submodules', {}).items():
                print(f'Submodule {path}: {commit} (intentionally uninitialized)')
            for item in manifest['patches']:
                print(item['file'], item['sha256'])
            if (root / 'source').exists():
                verify_source(root / 'source', manifest)
                print('Source: VERIFIED')
            else:
                print('Source: NOT PREPARED')
            print('Build marker:', (root / 'build-success.json').exists())
            print('Install marker:', (root / 'install-success.json').exists())
        elif args.action == 'prepare':
            prepare(profile, manifest, root)
        elif args.action in ('build','all'):
            build(profile, manifest, root, args.jobs)
            if args.action == 'all':
                install(profile, manifest, root)
        else:
            install(profile, manifest, root)
        print('PRODUCTION DEPLOYMENT: NOT PERFORMED')



if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, sp.CalledProcessError,
            ValueError, KeyError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
