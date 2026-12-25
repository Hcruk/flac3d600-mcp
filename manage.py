"""Per-user installer for verified, extracted releases. Run with Python 3.12+."""
import argparse
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib


NAME = 'flac3d600'
VERSION = '0.1.0-preview.4'
SOURCE = Path(__file__).resolve().parent
HOME = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex').resolve()
ROOT = Path(os.environ['LOCALAPPDATA']) / 'FLAC3D600-MCP' / hashlib.sha256(
    str(HOME).casefold().encode()).hexdigest()[:16]
STATE = ROOT / 'active.json'
FILES = ('src/server.py', 'src/engine_driver.py', 'checks/elastic.f3dat',
         'checks/invalid.f3dat', 'checks/verify.py', 'checks/test_boundaries.py',
         'checks/test_doctor.py', 'requirements.txt', 'doctor.py', 'manage.py',
         'LICENSE', 'THIRD_PARTY_NOTICES.txt', 'README.md', 'INSTALL.md', 'AGENTS.md', 'USER_GUIDE.md')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def registration():
    path = HOME / 'config.toml'
    if not path.exists():
        return None
    return tomllib.loads(path.read_text(encoding='utf-8-sig')).get('mcp_servers', {}).get(NAME)


def change(config):
    cli = shutil.which('codex')
    require(cli and Path(cli).suffix.lower() == '.exe', '未找到 Codex CLI 的 codex.exe。')
    if config is None:
        command = [cli, 'mcp', 'remove', NAME]
    else:
        command = [cli, 'mcp', 'add', NAME]
        for key, value in config['env'].items():
            command.extend(['--env', key + '=' + value])
        command.extend(['--', config['command'], *config['args']])
    subprocess.run(command, check=True, timeout=60, env=dict(os.environ, CODEX_HOME=str(HOME)))
    require(registration() == config, 'Codex 注册结果与预期不符。')


def commit(old, new):
    before = old['config'] if old else None
    after = new['config'] if new else None
    require(registration() == before, '配置已经变化，已停止切换。')
    pending = STATE.with_suffix('.tmp')
    if new:
        pending.write_text(json.dumps(new, indent=2), encoding='utf-8')
    try:
        change(after)
        if new:
            pending.replace(STATE)
        else:
            STATE.unlink()
    except BaseException:
        current = registration()
        if current == after and current != before:
            change(before)
        elif current != before:
            raise RuntimeError('配置出现额外变化，保留现场，请检查 Codex 注册。')
        if pending.exists() and new:
            pending.unlink()
        raise


def cleanup(folder, records):
    # Remove only recorded, unchanged files from this install, never the workspace.
    if folder.parent != ROOT or not folder.name.startswith('release-') or not folder.is_dir():
        return
    if folder.resolve() != folder or folder.is_junction() or folder.is_symlink():
        return
    dirs = {folder}
    include = folder / 'venv' / 'Include'
    if include.is_dir() and include.resolve() == include and not include.is_junction():
        dirs.add(include)
    for name, expected in records.items():
        path = folder / name
        try:
            if (not path.is_relative_to(folder) or '..' in Path(name).parts or
                    path.resolve() != path or path.is_symlink() or not path.is_file()):
                continue
            if digest(path) == expected:
                path.unlink()
                dirs.update(p for p in path.parents if p.is_relative_to(folder))
        except OSError:
            continue
    for path in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        try:
            path.rmdir()
        except OSError:
            pass
    if folder.exists():
        print('保留了新增、变动或占用中的文件。', folder)


def inventory(folder):
    return {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob('*')
            if p.is_file() and not p.is_symlink()}


def interpreter(folder):
    portable = folder / 'runtime/python.exe'
    return portable if portable.is_file() else folder / 'venv/Scripts/python.exe'


def copy_runtime(folder):
    runtime = SOURCE / 'runtime'
    records = json.loads((SOURCE / 'runtime.json').read_text(encoding='utf-8'))
    require('python.exe' in records and 'python313._pth' in records, '便携版清单不完整。')
    for name, expected in records.items():
        rel = Path(name)
        require(not rel.anchor and '..' not in rel.parts and ':' not in name, '运行库路径错误。')
        src = runtime / rel
        require(src.resolve() == src and src.is_file(), '运行库存在链接或文件缺失。')
        dest = folder / 'runtime' / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, dest)
        require(digest(dest) == expected, '运行库校验失败，请重新下载并核对安装包。')


def validate(folder, env):
    py = interpreter(folder)
    require(Path(env['FLAC3D600_WORKSPACE']).is_dir(), '专用算例目录不存在。')
    for test in ('test_doctor.py', 'test_boundaries.py', 'verify.py'):
        subprocess.run([py, '-B', '-X', 'utf8', folder / 'checks' / test],
                       check=True, timeout=120, env=dict(os.environ, **env))


def manage(args):
    old = json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else None
    current = registration()
    require(current == (old['config'] if old else None),
            '已有同名服务或配置曾被修改。为保护现有配置，未覆盖或移除。')
    if args.action == 'uninstall':
        if not old:
            print('没有需要卸载的服务。')
            return
        commit(old, None)
        cleanup(ROOT / old['folder'], old['files'])
        print('已解除注册，保留全部科研目录和计算结果。请重启 Codex。')
        return
    if args.action == 'check':
        require(old, '当前未安装。')
        folder = ROOT / old['folder']
        require(all(digest(folder / s) == old['files'][s] for s in FILES), '安装文件有变动。')
        require(str(interpreter(folder)) == current['command'], '解释器路径不符。')
        for name, expected in old['files'].items():
            if name.startswith('runtime/'):
                require(digest(folder / name) == expected, '便携运行库文件发生变化。')
        validate(folder, old['config']['env'])
        print('安装检查通过。', old['version'], old['config']['env']['FLAC3D600_WORKSPACE'])
        return
    if args.action == 'install' and old:
        require(old['version'] == VERSION, '已有其他版本，请使用 update。')
        print('本版本已经注册，未重复安装。需要验证时运行 check。')
        return
    require(args.action != 'update' or old, '尚未安装，请先使用 install。')
    require(shutil.which('codex'), '请先安装 Codex CLI 并确认命令可用。')
    previous = old['config']['env'] if old else {}
    probe = [sys.executable, '-B', '-X', 'utf8', SOURCE / 'doctor.py']
    for flag, value in (('--console', args.console or previous.get('FLAC3D600_CONSOLE')),
                        ('--workspace', args.workspace or previous.get('FLAC3D600_WORKSPACE'))):
        if value:
            probe.extend([flag, value])
    cfg = json.loads(subprocess.check_output(probe, timeout=45))
    workspace = Path(cfg['workspace'])
    require(not workspace.is_relative_to(ROOT) and not ROOT.is_relative_to(workspace),
            '请将科研目录和安装目录分开。')
    temp = os.environ.get('TEMP') or os.environ['TMP']
    env = dict(FLAC3D600_CONSOLE=cfg['console'], FLAC3D600_WORKSPACE=str(workspace),
               TEMP=temp, TMP=temp, PYTHONDONTWRITEBYTECODE='1')
    print('引擎', cfg['console'], '工作区', workspace, flush=True)
    workspace.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=ROOT, prefix='release-'))
    try:
        for name in FILES:
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / name, dest)
        if (SOURCE / 'runtime.json').exists() or (SOURCE / 'runtime').exists():
            print('正在复制并校验独立 Python 运行环境。', flush=True)
            copy_runtime(folder)
            py = interpreter(folder)
        else:
            py = folder / 'venv/Scripts/python.exe'
            print('正在建立独立 Python 环境并安装依赖。', flush=True)
            subprocess.run([sys.executable, '-m', 'venv', folder / 'venv'], check=True, timeout=180)
            subprocess.run([py, '-m', 'pip', 'install', '--disable-pip-version-check',
                            '--index-url', 'https://pypi.org/simple', '--only-binary=:all:',
                            '-r', folder / 'requirements.txt'], check=True, timeout=600)
            subprocess.run([py, '-m', 'pip', 'check'], check=True, timeout=60)
        validate(folder, env)
        config = dict(command=str(py), args=['-B', '-X', 'utf8', str(folder / 'src/server.py')], env=env)
        new = dict(version=VERSION, folder=folder.name, config=config, files=inventory(folder))
        commit(old, new)
    except BaseException:
        print('本次未正常完成。保留诊断目录', folder, file=sys.stderr)
        raise
    if old:
        cleanup(ROOT / old['folder'], old['files'])
    print('安装验收及注册成功。', VERSION, '请重启 Codex。工作区', workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'check', 'update', 'uninstall'])
    parser.add_argument('--console')
    parser.add_argument('--workspace')
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    require(ROOT.resolve() == ROOT, '安装目录不支持链接。')
    with (ROOT / 'manager.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        manage(args)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print('操作未完成，请查看上方失败步骤。退出码', exc.returncode, file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print('操作未完成。', exc, file=sys.stderr)
        sys.exit(1)
