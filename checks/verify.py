"""Exercise the real MCP stdio protocol and installed FLAC3D console."""

import asyncio
import math
import os
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


CHECKS = Path(__file__).resolve().parent
TOOLS = {'get_capabilities', 'run_dat', 'get_run_status', 'read_history'}


async def main():
    env = {'FLAC3D600_WORKSPACE': str(CHECKS),
           'FLAC3D600_CONSOLE': os.environ['FLAC3D600_CONSOLE']}
    server = StdioServerParameters(env=env, command=sys.executable, args=[str(CHECKS.parent / 'src' / 'server.py')])
    async with stdio_client(server) as (receive, send):
        async with ClientSession(receive, send) as session:
            await session.initialize()
            assert {tool.name for tool in (await session.list_tools()).tools} == TOOLS

            async def call(tool, **arguments):
                response = await session.call_tool(tool, arguments)
                if response.isError:
                    raise RuntimeError(response.content)
                return response.structuredContent

            async def wait(run_id):
                async with asyncio.timeout(35):
                    while True:
                        status = await call('get_run_status', run_id=run_id)
                        if status['status'] not in ('queued', 'running'):
                            return status
                        await asyncio.sleep(0.2)

            capabilities = await call('get_capabilities')
            assert capabilities['engine_found'], capabilities
            print(capabilities)

            elastic = await call('run_dat', dat_path=str(CHECKS / 'elastic.f3dat'),
                                 history_names=['axial_stress', 'axial_strain'], timeout_seconds=20)
            invalid = await call('run_dat', dat_path=str(CHECKS / 'invalid.f3dat'), timeout_seconds=12)
            assert elastic['run_id'] != invalid['run_id']
            assert capabilities['workspace_ready'] and not capabilities['diagnostics']
            assert capabilities['engine'] is capabilities['workspace'] is elastic['run_directory'] is None
            print(elastic)
            status = await wait(elastic['run_id'])
            assert status['status'] == 'succeeded', status
            first_page = await call('read_history', run_id=elastic['run_id'], name='axial_stress', limit=1)
            assert len(first_page['rows']) == 1 and first_page['next_offset'] == 1, first_page
            remaining = await call('read_history', run_id=elastic['run_id'], name='axial_stress', offset=1)
            stress = first_page['rows'] + remaining['rows']
            strain = (await call('read_history', run_id=elastic['run_id'], name='axial_strain'))['rows']
            assert len(stress) == len(strain) == 6, (stress, strain)
            assert stress[-1]['value'] < 0 and strain[-1]['value'] < 0, (stress, strain)
            for p_stress, p_strain in zip(stress, strain, strict=True):
                assert p_stress['step'] == p_strain['step'], (p_stress, p_strain)
                assert math.isclose(p_stress['value'], (2e8 + 4e8 / 3) * p_strain['value'],
                                    rel_tol=1e-5, abs_tol=1e-5), (p_stress, p_strain)
            print('Elastic final sample:', stress[-1], strain[-1])

            status = await wait(invalid['run_id'])
            assert status['status'] == 'failed' and not status['history_names'], status
            assert not status['log_tail'] and status['log_path'] is None
            assert status['error'] == 'Case failed. Inspect local run files.'
            print('Invalid case rejected. Diagnostics hidden.')


if __name__ == '__main__':
    asyncio.run(main())
