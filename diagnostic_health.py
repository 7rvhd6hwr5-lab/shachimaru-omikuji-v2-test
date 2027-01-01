"""Owner-only local health checks; no database mutations or secrets in output."""
import sqlite3
from pathlib import Path
from time import perf_counter
from PIL import Image


def inspect_health(actor_id, owner_id, data_dir, animation_dir):
    if actor_id != owner_id:
        raise PermissionError('Bot所有者専用')
    report = {'databases': {}, 'animations': {}}
    for name in ('omikuji.db', 'v2_queue.db', 'v2_licenses.db'):
        start = perf_counter()
        path = Path(data_dir) / name
        entry = {'status': 'missing'}
        if path.is_file():
            try:
                conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)
                try:
                    conn.execute('PRAGMA query_only=ON')
                    conn.execute('SELECT count(*) FROM sqlite_master').fetchone()
                    entry = {'status': 'readable'}
                finally:
                    conn.close()
            except (sqlite3.Error, OSError) as exc:
                entry = {'status': 'error', 'error_type': type(exc).__name__}
        entry['probe_ms'] = round((perf_counter()-start)*1000, 2)
        report['databases'][name] = entry
    for name in ('naro_normal.gif', 'naro_special1.gif', 'naro_special2.gif', 'naro_special3.gif'):
        start = perf_counter()
        path = Path(animation_dir) / name
        entry = {'status': 'missing'}
        if path.is_file():
            try:
                with Image.open(path) as im:
                    if im.format != 'GIF': raise ValueError('not GIF')
                    duration = 0
                    for i in range(im.n_frames):
                        im.seek(i); im.load(); duration += im.info.get('duration', 0)
                    entry = {'status': 'readable', 'frames': im.n_frames, 'duration_ms': duration, 'size': list(im.size), 'loop': im.info.get('loop')}
            except (OSError, ValueError, EOFError) as exc:
                entry = {'status': 'error', 'error_type': type(exc).__name__}
        entry['probe_ms'] = round((perf_counter()-start)*1000, 2)
        report['animations'][name] = entry
    normal = report['animations']['naro_normal.gif']
    for name, entry in report['animations'].items():
        if name != 'naro_normal.gif' and entry['status'] == 'missing':
            entry['fallback_available'] = normal['status'] == 'readable'
    return report
