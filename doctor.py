"""Read-only Windows preflight. No third-party modules or engine execution."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import string
import struct
import sys

EXE = 'flac3d600_console.exe'


def local(path):
    return path.is_absolute() and bool(re.fullmatch('[a-zA-Z]:', path.drive))


def roots():
    for letter in string.ascii_uppercase:
        drive = Path(letter + ':/')
        if ctypes.windll.kernel32.GetDriveTypeW(str(drive)) == 3:
            yield drive
            yield drive / 'Program Files'
            yield drive / 'Program Files' / 'Itasca'
            yield drive / 'Itasca'


def discover(search):
    found = set()
    for folder in search:
        try:
            for home in folder.glob('FLAC3D*'):
                file = home / 'exe64' / EXE
                if file.is_file() and not any(p.is_symlink() or p.is_junction()
                                              for p in (home, file.parent, file)):
                    found.add(file.resolve(strict=True))
        except OSError:
            continue
    return sorted(found)


def select(value, search):
    if value is not None:
        path = Path(value)
        if not local(path) or not path.is_file():
            raise ValueError('指定的控制台不存在，请检查本机绝对路径。')
        path = path.resolve(strict=True)
        if path.name.lower() != EXE or not local(path):
            raise ValueError('请选择 ' + EXE)
        return path
    matches = discover(search)
    if not matches:
        raise ValueError('未找到 FLAC3D 6.0，请使用 --console 指定 ' + EXE)
    if len(matches) > 1:
        raise ValueError('找到多套安装，请使用 --console 选择一项。\n' + '\n'.join(map(str, matches)))
    return matches[0]


def workspace(path):
    if not local(path):
        raise ValueError('工作目录须使用本地绝对路径。')
    path = path.resolve()
    if not local(path) or path.parent == path or path == Path.home().resolve():
        raise ValueError('请选择专用算例子目录。')
    if path.exists() and not path.is_dir():
        raise ValueError('工作目录不能指向文件。')
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--console', default=os.getenv('FLAC3D600_CONSOLE'))
    parser.add_argument('--workspace', default=os.getenv('FLAC3D600_WORKSPACE'))
    args = parser.parse_args()
    if sys.platform != 'win32' or sys.version_info < (3, 12) or struct.calcsize('P') != 8:
        parser.error('请使用 Windows 64 位 Python 3.12 或更高版本。')
    try:
        engine = select(args.console, roots())
        folder = workspace(Path(args.workspace) if args.workspace is not None
                           else Path.home() / 'FLAC3D600-Cases')
        info = engine.parent.parent / 'totalversion.txt'
        match = re.search(r'TOTAL_VERSION\s+(\d+)', info.read_text(
            encoding='ascii', errors='replace')) if info.is_file() else None
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    temp = os.getenv('TEMP') or os.getenv('TMP')
    if not temp or not local(Path(temp)) or not temp.isascii() or not Path(temp).is_dir():
        parser.error('请为本次安装和 MCP 服务指定用户独享、已存在的 ASCII 本地 TEMP 和 TMP 目录。')
    print(json.dumps(dict(python=sys.version.split()[0], interpreter=sys.executable,
                          build='6.00.' + match[1] if match else None,
                          console=str(engine), workspace=str(folder),
                          workspace_exists=folder.is_dir(), codex=shutil.which('codex'),
                          server=str(Path(__file__).resolve().parent / 'src' / 'server.py')),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
