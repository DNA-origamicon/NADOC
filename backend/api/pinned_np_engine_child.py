"""Fixed isolated entry point; never accepts a module name or archive path from JSON."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time


def main():
    root, identity, parent_id, parent_token, engine_id = sys.argv[1:]
    root = Path(root).resolve()
    if not root.name.startswith('nadoc-pinned-engine-'):
        raise ValueError('Invalid owned engine directory')
    import psutil
    def watch_parent():
        while True:
            time.sleep(.25)
            try:
                if parent_token.startswith('ticks:'):
                    stat = Path(f'/proc/{parent_id}/stat').read_text()
                    ticks = stat[stat.rfind(')') + 2:].split()[19]
                    alive = parent_token == f'ticks:{ticks}'
                else:
                    alive = psutil.Process(int(parent_id)).create_time() == float(parent_token.split(':', 1)[1])
            except (psutil.Error, OSError, IndexError, ValueError):
                alive = False
            if not alive:
                shutil.rmtree(root, ignore_errors=True)
                os._exit(125)
    threading.Thread(target=watch_parent, daemon=True).start()
    sys.path.insert(0, str(root))
    # Imports and diagnostic prints must not corrupt the bounded JSON channel.
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from backend.core.models import Design
            from backend.api.part_proof_commands import execute_long
            from backend.api.pinned_np_engine import installed_manifest
            from backend.core.part_numerical_runtime import digest
            raw = sys.stdin.buffer.read(32_000_001)
            if len(raw) > 32_000_000:
                raise ValueError('Engine input exceeds its transport bound')
            request = json.loads(raw)
            if digest(installed_manifest(engine_id)) != identity:
                raise ValueError('Isolated engine source differs from the registered pin')
            source = Design.model_validate(request['design'])
            if source.model_dump(mode='json') != request['design']:
                raise ValueError('Archived engine cannot represent the complete source schema')
            result = execute_long(request['kind'], source, request['params'])
            response = {'design': result.model_dump(mode='json')}
    except Exception as error:
        response = {'error': {'code': getattr(error, 'code', 'engine_execution_error'), 'detail': str(error)}}
    encoded = json.dumps(response, separators=(',', ':'), allow_nan=False).encode()
    if len(encoded) > 64_000_000:
        encoded = b'{"error":{"code":"engine_output_limit","detail":"Archived result exceeds transport bound"}}'
    sys.stdout.buffer.write(encoded)


if __name__ == '__main__':
    main()
