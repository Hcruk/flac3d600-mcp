"""Local stdio MCP for the FLAC3D 6.0 console engine."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any

from mcp.server.fastmcp import FastMCP


def configured_path(key: str) -> Path | None:
    value = os.environ.get(key)
    if not value or not Path(value).is_absolute() or not re.fullmatch('[A-Za-z]:', Path(value).drive):
        return None
    try:
        return Path(value).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None


WORKSPACE = configured_path('FLAC3D600_WORKSPACE')
ENGINE = configured_path('FLAC3D600_CONSOLE')
DIAGNOSTICS = os.environ.get('FLAC3D600_DIAGNOSTICS') == '1'
CASE_TYPES = {'.dat', '.f3dat', '.sav', '.f3sav', '.fis', '.txt', '.csv', '.grd', '.f3grid'}
HISTORY_NAME = re.compile(r'[a-zA-Z0-9_. -]{1,80}')


@dataclass
class Run:
    directory: Path
    histories: dict[str, Path]
    status: str = 'queued'
    exit_code: int | None = None
    error: str | None = None


@dataclass
class State:
    runs: dict[str, Run] = field(default_factory=dict)
    tasks: set[asyncio.Task] = field(default_factory=set)
    console_slot: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(1))


state = State()


@asynccontextmanager
async def lifespan(_: FastMCP) -> AsyncIterator[None]:
    try:
        yield
    finally:
        tasks = tuple(state.tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


mcp = FastMCP('FLAC3D 6.0', lifespan=lifespan)


def workspace_ready() -> bool:
    return bool(WORKSPACE and WORKSPACE.parent != WORKSPACE and WORKSPACE.is_dir())


def engine_ready() -> bool:
    return bool(ENGINE and ENGINE.name.lower() == 'flac3d600_console.exe' and ENGINE.is_file())


def workspace_path(value: str) -> Path:
    if not workspace_ready():
        raise ValueError('Configure FLAC3D600_WORKSPACE as a dedicated local directory')
    raw = Path(value)
    if (not value.strip() or (raw.anchor and not raw.is_absolute())
            or (raw.drive and raw.drive.lower() != WORKSPACE.drive.lower())
            or any(':' in part or part == '..' or part.endswith((' ', '.'))
                   for part in raw.parts if part != raw.anchor)):
        raise ValueError('Invalid workspace path')
    candidate = WORKSPACE / raw
    if not candidate.is_relative_to(WORKSPACE):
        raise ValueError('Input must be within the configured workspace')
    try:
        path = WORKSPACE
        for part in candidate.relative_to(WORKSPACE).parts:
            path /= part
            if part.startswith('.') or path.is_symlink() or path.is_junction():
                raise ValueError('Linked paths are not supported')
        path = path.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise ValueError('Input must exist and contain no links') from None
    if not path.is_relative_to(WORKSPACE):
        raise ValueError('Input must be within the configured workspace')
    if path.is_file() and path.stat().st_nlink != 1:
        raise ValueError('Hard-linked inputs are not supported')
    return path


def flac_path(path: Path) -> str:
    value = path.as_posix()
    if any(ord(c) < 32 or c in "'[]" for c in value):
        raise ValueError('Unsupported character in FLAC3D command path')
    return value


def child_environment() -> dict[str, str]:
    # Pass Windows runtime settings, not the entire MCP client's environment.
    keys = {'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'PATH', 'COMSPEC', 'PATHEXT',
            'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMDATA', 'USERPROFILE',
            'APPDATA', 'LOCALAPPDATA', 'HOMEDRIVE', 'HOMEPATH', 'USERNAME',
            'COMPUTERNAME', 'SYSTEMDRIVE', 'NUMBER_OF_PROCESSORS', 'PUBLIC'}
    return {k: v for k, v in os.environ.items() if k.upper() in keys}


def raise_walk_error(error: OSError) -> None:
    raise error


def stage_case(run: Run, entry: Path, source: Path | None) -> tuple[Path, Path]:
    case = run.directory / 'case'
    entry = workspace_path(str(entry))
    if source is None:
        case.mkdir()
        dat = case / entry.name
        shutil.copyfile(entry, dat)
    else:
        source = workspace_path(str(source))
        if source == WORKSPACE or run.directory.is_relative_to(source):
            raise ValueError('Use a dedicated case subdirectory')
        case.mkdir()
        for folder, dirs, files in source.walk(on_error=raise_walk_error):
            for name in dirs + files:
                item = folder / name
                if name.startswith('.') or item.is_symlink() or item.is_junction():
                    raise ValueError('Hidden names and links are not allowed in case folders')
                if item.is_dir():
                    (case / item.relative_to(source)).mkdir()
                elif item.is_file() and item.suffix.lower() in CASE_TYPES:
                    shutil.copyfile(workspace_path(str(item)), case / item.relative_to(source))
                else:
                    raise ValueError('Unsupported case dependency')
        dat = case / entry.relative_to(source)

    # The 6.0 embedded interpreter misdecodes non-ASCII program-call paths.
    # Keep relative includes rooted in the same staged directory.
    if not dat.name.isascii():
        with tempfile.NamedTemporaryFile(dir=dat.parent, prefix='entry-', suffix=dat.suffix,
                                         delete=False) as alias:
            with dat.open('rb') as original:
                shutil.copyfileobj(original, alias)
        dat = Path(alias.name)
    if not dat.as_posix().isascii():
        raise ValueError('Use an ASCII temporary root and ASCII case subfolders')
    control = run.directory / 'control'
    control.mkdir()
    request = control / 'request.json'
    request.write_text(json.dumps({
        'dat': flac_path(dat),
        'histories': [{'name': name, 'path': flac_path(path)} for name, path in run.histories.items()],
    }), encoding='ascii')
    driver = control / 'engine_driver.py'
    shutil.copy2(Path(__file__).with_name(driver.name), driver)
    startup = control / 'run.f3dat'
    startup.write_text('\n'.join([
        'program pagination off',
        f"program log-file '{flac_path(run.directory / 'engine.log')}'",
        'program log on',
        'python import sys',
        'python-reset-state false',
        f"python execfile('{flac_path(driver)}')",
        f"python run_request('{flac_path(request)}')",
        f"model save '{flac_path(control / 'final.sav')}'",
        'program log off',
        'program quit',
        '',
    ]), encoding='mbcs')
    return case, startup


async def execute(run: Run, entry: Path, source: Path | None, timeout_seconds: int) -> None:
    async with state.console_slot:
        await execute_in_console(run, entry, source, timeout_seconds)


async def execute_in_console(run: Run, entry: Path, source: Path | None, timeout_seconds: int) -> None:
    process = None
    try:
        run.status = 'running'
        case, startup = await asyncio.to_thread(stage_case, run, entry, source)
        startup_info = subprocess.STARTUPINFO()
        startup_info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup_info.wShowWindow = subprocess.SW_HIDE
        process = await asyncio.create_subprocess_exec(
            str(ENGINE), str(startup), cwd=case, startupinfo=startup_info, env=child_environment(),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        outcome = run.directory / 'control' / 'outcome.json'
        async with asyncio.timeout(timeout_seconds):
            while process.returncode is None:
                if outcome.is_file():
                    record = json.loads(outcome.read_text(encoding='ascii'))
                    if not record['success']:
                        raise RuntimeError(record['error'])
                    await process.wait()
                    break
                await asyncio.sleep(0.1)
        run.exit_code = process.returncode
        if run.exit_code != 0 or not outcome.is_file():
            raise RuntimeError('FLAC3D exited without a successful completion record')
        record = json.loads(outcome.read_text(encoding='ascii'))
        if not record['success']:
            raise RuntimeError(record['error'])
        if missing := [name for name, path in run.histories.items() if not path.is_file()]:
            raise RuntimeError(f'FLAC3D did not export these histories: {missing}')
        run.status = 'succeeded'
    except TimeoutError:
        run.error = f'FLAC3D exceeded {timeout_seconds} seconds'
        run.status = 'timed_out'
    except asyncio.CancelledError:
        run.status = 'cancelled'
        raise
    except Exception as error:
        run.error = str(error)[:2000] if DIAGNOSTICS else 'Case failed. Inspect local run files.'
        run.status = 'failed'
    finally:
        if process is not None and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            run.exit_code = await process.wait()


def require_run(run_id: str) -> Run:
    if run_id not in state.runs:
        raise ValueError('Unknown run ID in this MCP session')
    return state.runs[run_id]


def log_tail(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        return ''
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size - 8000))
        return '\n'.join(stream.read(8000).decode('mbcs', errors='replace').splitlines()[-35:])


@mcp.tool()
def get_capabilities() -> dict[str, Any]:
    """Report the local engine configuration and the available batch features."""
    version_file = ENGINE.parent.parent / 'totalversion.txt' if engine_ready() else None
    build = None
    if version_file and version_file.is_file():
        match = re.search(r'TOTAL_VERSION\s+(\d+)', version_file.read_text(encoding='ascii', errors='replace'))
        if match:
            build = f'6.00.{match[1]}'
    return {
        'engine': str(ENGINE) if ENGINE and DIAGNOSTICS else None, 'engine_found': engine_ready(), 'installed_build': build,
        'workspace': str(WORKSPACE) if WORKSPACE and DIAGNOSTICS else None,
        'workspace_ready': workspace_ready(), 'diagnostics': DIAGNOSTICS,
        'case_extensions': sorted(CASE_TYPES), 'transport': 'stdio', 'max_parallel_runs': 1,
        'input_extensions': ['.dat', '.f3dat'], 'history_source': 'FLAC3D history export',
    }


@mcp.tool()
async def run_dat(
    dat_path: str, history_names: list[str] | None = None, case_directory: str | None = None,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Queue a trusted .dat/.f3dat file. Pass named histories to export after the run.

    Paths are relative to the configured workspace or absolute within it. Pass an
    optional dedicated case subfolder for dependencies. Only run trusted models:
    engine commands can execute code with the local user's permissions.
    """
    if not engine_ready():
        raise ValueError('Configure FLAC3D600_CONSOLE with the local FLAC3D console executable')
    entry = workspace_path(dat_path)
    if not entry.is_file() or entry.suffix.lower() not in ('.dat', '.f3dat'):
        raise ValueError('dat_path must be a .dat or .f3dat file')
    flac_path(Path(entry.name))
    source = workspace_path(case_directory) if case_directory is not None else None
    if source is not None and (source == WORKSPACE or not source.is_dir() or not entry.is_relative_to(source)):
        raise ValueError('Use a dedicated case subfolder containing dat_path')
    names = history_names or []
    if len(names) > 64 or any(not name.strip() or not HISTORY_NAME.fullmatch(name) for name in names):
        raise ValueError('Supply up to 64 history names using letters, digits, spaces, dots, underscores or hyphens')
    if len(set(names)) != len(names) or not 1 <= timeout_seconds <= 86400:
        raise ValueError('History names must be unique and timeout_seconds must be between 1 and 86400')

    directory = Path(tempfile.mkdtemp(prefix='flac3d600-mcp-'))
    run = Run(directory, {name: directory / f'history-{index}.his' for index, name in enumerate(names, 1)})
    run_id = directory.name
    state.runs[run_id] = run
    task = asyncio.create_task(execute(run, entry, source, timeout_seconds))
    state.tasks.add(task)
    task.add_done_callback(state.tasks.discard)
    return {'run_id': run_id, 'status': run.status, 'run_directory': str(directory) if DIAGNOSTICS else None}


@mcp.tool()
def get_run_status(run_id: str) -> dict[str, Any]:
    """Return the run state, engine exit code, available history names and recent engine log."""
    run = require_run(run_id)
    log = run.directory / 'engine.log'
    return {
        'run_id': run_id, 'status': run.status, 'exit_code': run.exit_code, 'error': run.error,
        'history_names': list(run.histories) if run.status == 'succeeded' else [],
        'log_path': str(log) if DIAGNOSTICS else None, 'log_tail': log_tail(log) if DIAGNOSTICS else '',
    }


def history_rows(path: Path):
    with path.open(encoding='ascii') as source:
        for line in source:
            fields = line.split()
            if len(fields) != 2:
                continue
            try:
                step, value = map(float, fields)
            except ValueError:
                continue
            yield {'step': step, 'value': value if math.isfinite(value) else None}


@mcp.tool()
def read_history(run_id: str, name: str, offset: int = 0, limit: int = 1000) -> dict[str, Any]:
    """Read a page of (step, value) samples for one history from a successful run."""
    run = require_run(run_id)
    if run.status != 'succeeded' or name not in run.histories:
        raise ValueError('Choose an exported history from a successful run')
    if offset < 0 or not 1 <= limit <= 5000:
        raise ValueError('offset must be nonnegative and limit must be between 1 and 5000')
    path = run.histories[name]
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError('History unavailable')
    rows = list(islice(history_rows(path), offset, offset + limit + 1))
    return {
        'name': name, 'offset': offset, 'rows': rows[:limit],
        'next_offset': offset + limit if len(rows) > limit else None, 'path': str(path) if DIAGNOSTICS else None,
    }


if __name__ == '__main__':
    mcp.run(transport='stdio')
