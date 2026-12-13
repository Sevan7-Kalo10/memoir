#!/usr/bin/env python3
"""memoir pending: a follow-up list that survives a session that never closes.

Memory has two failure modes the hot layer cannot fix on its own: something
worth keeping is noticed mid-session and lost when the session dies before
the close workflow, and "unresolved" items in hot memory carry no date, so
nothing ever brings them back. This script is the cheap fix for both.

Store: $MEMOIR_STORE, else ./memory. File: .pending.txt, one item per line:
    due-date | text | created-date

    memoir_pending.py add "ask about the VPS" [--due 2026-12-18 | --nodue]
    memoir_pending.py list      # SessionStart hook; silent until something is due
    memoir_pending.py done 2    # by the index printed by list
    memoir_pending.py --selftest

`add` defaults to +3 days: unresolved things come back after 3-7 days.
"""
import os
import sys
import io
import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

STORE = os.environ.get('MEMOIR_STORE') or os.path.join(os.getcwd(), 'memory')
PATH = os.environ.get('MEMOIR_PENDING') or os.path.join(STORE, '.pending.txt')
DEFAULT_DAYS = 3
MAX_PRINT = 5
NEVER = '9999-12-31'


def today():
    return datetime.date.today()


def read(path):
    items = []
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            line = line.rstrip('\n')
            if not line.strip():
                continue
            parts = [p.strip() for p in line.split('|')]
            while len(parts) < 3:
                parts.append('')
            items.append({'due': parts[0], 'text': parts[1], 'made': parts[2], 'raw': line})
    return items


def write(path, items):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for it in items:
            f.write(it['raw'] + '\n')
    os.replace(tmp, path)


def due_items(items, day=None):
    day = day or today()
    out = []
    for it in items:
        try:
            d = datetime.date.fromisoformat(it['due'])
        except Exception:
            continue
        if d <= day:
            out.append((d, it))
    out.sort(key=lambda x: x[0])
    return out


def cmd_add(argv):
    text = ' '.join(a for a in argv if not a.startswith('--')) or '(empty)'
    nodue = '--nodue' in argv
    due = None
    for i, a in enumerate(argv):
        if a == '--due' and i + 1 < len(argv):
            due = argv[i + 1]
    if due:
        try:
            due = datetime.date.fromisoformat(due).isoformat()
        except Exception:
            print('--due needs YYYY-MM-DD')
            return 2
    elif nodue:
        due = NEVER
    else:
        due = (today() + datetime.timedelta(days=DEFAULT_DAYS)).isoformat()
    items = read(PATH)
    items.append({'due': due, 'text': text, 'made': today().isoformat(),
                  'raw': f'{due} | {text} | {today().isoformat()}'})
    write(PATH, items)
    print(f'recorded: {text} ({due if not nodue else "no reminder"})')
    return 0


def cmd_list(_argv):
    due = due_items(read(PATH))
    if not due:
        return 0
    print(f'[memoir pending] {len(due)} item(s) due:')
    for i, (d, it) in enumerate(due[:MAX_PRINT], 1):
        late = (today() - d).days
        tag = f'{late}d late' if late > 0 else 'today'
        print(f'  {i}. {it["text"]}  [{tag}]')
    if len(due) > MAX_PRINT:
        print(f'  ... {len(due) - MAX_PRINT} more')
    return 0


def cmd_done(argv):
    if not argv or not argv[0].isdigit():
        print('usage: done <index from list>')
        return 2
    n = int(argv[0])
    items = read(PATH)
    due = due_items(items)
    if not 1 <= n <= len(due):
        print('index out of range')
        return 2
    target = due[n - 1][1]['raw']
    write(PATH, [it for it in items if it['raw'] != target])
    print(f'done: {due[n - 1][1]["text"]}')
    return 0


def selftest():
    global PATH
    old = PATH
    PATH = os.path.join(os.environ.get('TEMP') or '.', 'memoir_pending_selftest.txt')
    if os.path.exists(PATH):
        os.remove(PATH)
    try:
        assert read(PATH) == []
        cmd_add(['check it', '--due', '2020-01-01'])
        cmd_add(['never', '--nodue'])
        items = read(PATH)
        assert len(items) == 2, items
        due = due_items(items)
        assert len(due) == 1 and 'check it' in due[0][1]['text'], due
        cmd_done(['1'])
        assert len(read(PATH)) == 1
        print('selftest ok')
    finally:
        if os.path.exists(PATH):
            os.remove(PATH)
        PATH = old


def main(argv):
    if not argv or argv[0] == 'list':
        return cmd_list(argv[1:])
    if argv[0] == '--selftest':
        selftest()
        return 0
    cmd = {'add': cmd_add, 'done': cmd_done}.get(argv[0])
    if not cmd:
        print(__doc__)
        return 2
    return cmd(argv[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
