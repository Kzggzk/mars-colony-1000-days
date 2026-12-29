#!/usr/bin/env python3
"""Run beside run.py. Prime selected plates with a real, verified frame 0."""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True
import copy
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from run import Rebuild, need, parse, ranges, read, stamp

BATCH = 64  # Bound temporary storage and the cost of an interrupted batch.


def files(folder, f):
    return folder / f'{f:05d}.png', folder / f'records/{f:05d}.json'


def same_zero(previous, fresh):
    # A valid existing f0 can keep its timestamp. Never use it for priming.
    def stable(p):
        data = read(p)
        for key in ('utc', 'ms', 'reason', 'geometries'):
            data.pop(key, None)
        return json.dumps(data, separators=(',', ':'), ensure_ascii=False)
    return stable(previous) == stable(fresh)


class Prepared(Rebuild):
    def prepare(self, view, dest, rows, batch, idx):
        tag = 'seek-%s-%04d' % (view, idx)
        log = self.logs / tag
        log.mkdir()
        # Only a verified pair from this same job may enter the temporary
        # selection. Rebuild.plates additionally checks camera, clock and key.
        ready = {f for f in batch if self.damaged(*files(dest, f), rows[f]) is None}
        with tempfile.TemporaryDirectory(prefix=tag+'-', dir=self.out/'tmp') as tmp:
            child = copy.copy(self)
            child.a = copy.copy(self.a)
            child.a.workers = 1
            child.out = child.a.out = Path(tmp)
            child.logs = log
            child.frames = child.a.frameset = sorted({0, *batch})
            child.first, child.last = 0, child.frames[-1]
            child.range = ranges(child.frames)
            child.summary = dict(status='RUNNING', started=stamp(), view=view, workers=1,
                                 requested=len(child.frames), ranges=child.range,
                                 lockSHA256=self.summary['lockSHA256'], steps=[], segments={})
            plates = child.out / 'plates' / view
            (plates / 'records').mkdir(parents=True)
            for f in sorted(ready - {0}):
                for src, dst in zip(files(dest, f), files(plates, f)):
                    shutil.copyfile(src, dst)
            print('seek', view, child.range, '• one fresh context, f0 first', flush=True)
            try:
                # Unmodified stock renderer, incl. its independent audit pass
                # and exact byte-level check against every release row.
                folder, doc = Rebuild.plates(child, view)
                history = [json.loads(s) for s in (folder/'render.jsonl').read_text().splitlines()]
                opened = [r for r in history if r.get('phase') == 'open']
                draws = [r for r in history if r.get('phase') == 'frame']
                numbers = [r['f'] for r in draws]
                need(doc['workers'] == 1 and doc['retries'] == 0 and len(opened) == 1,
                     'Lost the prepared context. Run the same command again.')
                need(numbers and numbers[0] == 0 and numbers == sorted(set(numbers))
                     and len(numbers) == doc['created'] and set(numbers) <= set(child.frames)
                     and all(r['id'] == 0 and r['attempt'] == 1 and r['sha256'] == rows[r['f']][3]
                             for r in draws), 'Unverified first draw, worker or PNG')
                for name in ('render.jsonl', 'render.json', 'audit.json'):
                    shutil.copyfile(folder/name, log/('prepared-'+name))
                # Keep only the requested, accepted changes. Unrequested f0
                # never leaves temporary storage; records are installed last.
                install = sorted(set(numbers) & set(batch))
                if 0 in install and 0 in ready and same_zero(files(dest, 0)[1], files(folder, 0)[1]):
                    install.remove(0)
                for f in install:
                    for src, dst in zip(files(folder, f), files(dest, f)):
                        if dst.exists():
                            old = self.logs / 'rejected' / view / dst.relative_to(dest)
                            old.parent.mkdir(parents=True, exist_ok=True)
                            os.replace(dst, old)
                        os.replace(src, dst)
                detail = dict(log=tag, requested=ranges(batch), drawn=numbers, installed=install,
                              retained=sorted(set(batch)-set(install)), zeroSHA256=draws[0]['sha256'],
                              preparedSHA256=doc['sequenceSHA256'])
                child.summary.update(status='PASS', result=detail)
                return detail
            except BaseException as e:
                child.summary.update(status='FAIL', error=self.safe(str(e))[:960])
                raise
            finally:
                child.summary.update(finished=stamp())
                child.flush()

    def plates(self, view):
        if self.a.full or self.a.verify_only:
            return super().plates(view)
        key = 'phone' if view == 'phone' else '4k'
        ref = read(self.stage / f'evidence/release/plates/final-{key}.json')
        rows = {r[0]: r for r in ref['rows']}
        dest = self.out / 'plates' / view
        (dest / 'records').mkdir(parents=True, exist_ok=True)
        info = dict(workers=1, batchLimit=BATCH, batches=[])
        self.summary.setdefault('seek', {})[view] = info
        for i in range(0, len(self.frames), BATCH):
            detail = self.prepare(view, dest, rows, self.frames[i:i+BATCH], i//BATCH)
            info['batches'].append(detail)
            self.flush()
        info['installed'] = sum(len(d['installed']) for d in info['batches'])
        info['retained'] = len(self.frames) - info['installed']
        # Keep the standard render/audit, frame counts, movie and audio
        # pipeline strictly on the caller's selection, excluding warm-ups.
        folder, doc = super().plates(view)
        need(doc['created'] == 0 and doc['reused'] == len(self.frames),
             'Selection changed after priming. Do not use concurrent writers.')
        return folder, doc


if __name__ == '__main__':
    try:
        Prepared(parse()).run()
    except (RuntimeError, ValueError, OSError, KeyError, subprocess.CalledProcessError) as e:
        print('STOP:', e, file=sys.stderr)
        sys.exit(2)
