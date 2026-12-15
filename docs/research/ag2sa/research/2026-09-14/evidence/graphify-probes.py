import json, tempfile, threading, fcntl
from pathlib import Path
from unittest.mock import patch
from graphify.watch import _rebuild_lock, _queue_pending, _drain_pending
from graphify.extract import extract
from graphify.extractors.dart import extract_dart

with tempfile.TemporaryDirectory(prefix='graphify-review-') as td:
    root = Path(td)
    attempted, acquired, release = threading.Event(), threading.Event(), threading.Event()
    original_flock = fcntl.flock
    results = {}
    def wrapped_flock(fd, flags):
        if threading.current_thread().name == 'waiter' and flags == fcntl.LOCK_EX:
            attempted.set()
        return original_flock(fd, flags)
    def waiter():
        with _rebuild_lock(root, blocking=True) as ok:
            results['waiting_writer_acquired'] = ok
            acquired.set()
            release.wait(5)
    with patch.object(fcntl, 'flock', wrapped_flock):
        with _rebuild_lock(root) as first:
            thread = threading.Thread(target=waiter, name='waiter')
            thread.start()
            assert attempted.wait(3)
        assert acquired.wait(3)
        with _rebuild_lock(root) as third:
            results['third_writer_acquired_while_waiter_holds_lock'] = third
        release.set()
        thread.join()
    print('POSIX_LOCK', json.dumps(results))

    _queue_pending(root, [Path('first.py')])
    original_read_text = Path.read_text
    def appended_after_read(path, *args, **kwargs):
        value = original_read_text(path, *args, **kwargs)
        if path.name == '.pending_changes':
            _queue_pending(root, [Path('late.py')])
        return value
    with patch.object(Path, 'read_text', appended_after_read):
        drained = _drain_pending(root)
    print('PENDING_QUEUE', json.dumps({'drained': [str(p) for p in drained], 'next_drain': [str(p) for p in _drain_pending(root)]}))

    dart = root / 'strings.dart'
    dart.write_text("const example = '''\nclass Phantom {}\n''';\nclass Real {}\n")
    d = extract_dart(dart)
    print('DART_MULTILINE_STRING', json.dumps({'labels': [n['label'] for n in d['nodes']], 'phantom_edges': [e for e in d['edges'] if 'phantom' in e['target'].lower()]}))

    a, b = root/'caller.py', root/'helper.py'
    a.write_text('def run(helper):\n    return helper()\n')
    b.write_text('def helper():\n    return 1\n')
    r = extract([a,b], cache_root=root/'cache-out', root=root, parallel=False)
    print('PYTHON_SHADOWED_PARAMETER', json.dumps({'calls': [e for e in r['edges'] if e.get('relation')=='calls']}))
