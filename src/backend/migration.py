"""Preview and merge a local StormNotebook library without starting the old program."""
from contextlib import closing, contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

import live
import reader
from situation.service import validate_recap, validate_style
from situation.hud import Hud
from situation.brief import from_saved as import_brief


def source_database(folder, target):
    if not isinstance(folder, str) or not folder.strip():
        raise ValueError('请选择旧版本文件夹。')
    path = Path(folder.strip().strip('"'))
    if not path.is_absolute() or str(path).startswith('\\\\') or not path.is_dir():
        raise ValueError('请选择本机上的旧版本文件夹，或粘贴完整路径。')
    base = reader.home(path.resolve(strict=True))
    source = reader.database_in(base)
    if not source.is_file():
        source = reader.database_in(base / 'StormNotebook')
    if not source.is_file():
        raise ValueError('没有找到 notebook.sqlite。请选择旧版「启动风暴小本本.cmd」所在的文件夹。')
    if target.exists() and source.samefile(target):
        raise ValueError('这是当前正在使用的数据库，请选择另一个旧版本文件夹。')
    return source.resolve(strict=True)


@contextmanager
def snapshot(source):
    # Never let SQLite create WAL/SHM files in the old installation. Rebuild the
    # shared memory index locally when a committed WAL was left by an abrupt exit.
    wal = source.with_name(source.name + '-wal')
    journal = source.with_name(source.name + '-journal')
    if journal.exists() and journal.stat().st_size:
        raise ValueError('旧版数据库有未完成的事务，请先在旧版正常启动并退出。')

    def stamps():
        paths = (source, wal) if wal.is_file() else (source,)
        return [(s.st_size, s.st_mtime_ns) for s in map(Path.stat, paths)]

    before = stamps()
    with tempfile.TemporaryDirectory(prefix='StormNotebook-') as temp:
        for path in (source, wal)[:len(before)]:
            shutil.copyfile(path, Path(temp) / path.name)
        if stamps() != before:
            raise ValueError('旧版数据仍在变化，请关闭旧版和标签编辑器再试。')
        uri = (Path(temp) / source.name).as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as old:
            old.execute('PRAGMA trusted_schema=OFF')
            old.execute('PRAGMA query_only=ON')
            tables = {row[1] for row in old.execute('PRAGMA table_list') if row[2] == 'table'}
            if not {'files', 'tags', 'settings'} <= tables or old.execute('PRAGMA quick_check').fetchone() != ('ok',):
                raise ValueError('请选择完整的风暴小本本旧版数据库。')
            yield old, before


def valid_game(uid, payload):
    # The main library and the postgame watcher both unpack this data at startup.
    if not isinstance(uid, str) or not re.fullmatch('[0-9a-f]{24}', uid):
        return False
    try:
        date, title, mode, players, build = json.loads(payload)
        return (isinstance(date, str) and isinstance(title, str) and type(build) is int
                and (mode is None or type(mode) is int) and isinstance(players, list)
                and all(isinstance(p, list) and len(p) == 6
                        and all(isinstance(x, str) for x in p[:3])
                        and all(type(x) is int or x is None for x in p[3:]) for p in players))
    except (TypeError, ValueError, RecursionError):
        return False


def combine_tags(current, other):
    seen = {label.strip() for label in re.split(r'[,，\n]', current)}
    incoming = [label.strip() for label in re.split(r'[,，\n]', other) if label.strip()]
    if not current and len(incoming) == len(set(incoming)):
        return other
    extra = []
    for label in incoming:
        if label not in seen:
            seen.add(label)
            extra.append(label)
    return '\n'.join(([current] if current else []) + extra)


def preferences(old, current):
    result = {}
    for key in ('live', 'post_popup', 'situation_live', 'situation_recap', 'situation_style', 'replay_folder', 'brief', 'score_hud'):
        if key in current or key not in old:
            continue
        value = old[key]
        if not isinstance(value, str):
            continue
        try:
            if key == 'live':
                config = live.validate_config(json.loads(value))
                if 'live_hide_30_migrated' not in old and config['seconds'] == 45:
                    config['seconds'] = 30
                value = reader.dump(config)
            elif key == 'situation_recap':
                value = reader.dump(validate_recap(json.loads(value)))
            elif key == 'situation_style':
                value = validate_style(value)
            elif key == 'score_hud':
                value = reader.dump(Hud.validate(json.loads(value)))
            elif key == 'brief':
                value = reader.dump(import_brief(json.loads(value)))
            elif key == 'replay_folder':
                path = Path(value)
                if not path.is_absolute() or str(path).startswith('\\\\') or not path.is_dir():
                    continue
            elif value not in ('0', '1'):
                continue
            result[key] = value
        except (ValueError, TypeError, OSError, RecursionError):
            continue
    return result


def plan(old, current):
    paths = {os.path.normcase(path): (path, uid, error)
             for path, uid, error in current.execute('SELECT path,uid,error FROM files')}
    known = {uid for _, uid, error in paths.values() if not error}
    added = set()
    files, tags = [], []
    skipped = conflicts = too_long = combined = 0
    for row in old.execute('SELECT path,stamp,owner,uid,payload,error FROM files ORDER BY path'):
        path, stamp, owner, uid, payload, error = row
        if (error or not all(isinstance(x, str) for x in row) or not path
                or not valid_game(uid, payload)):
            skipped += 1
            continue
        key = os.path.normcase(path)
        prior = paths.get(key)
        if prior and not prior[2]:
            conflicts += int(prior[1] != uid)
            continue
        # Keep alternate replay sources for chat, account identification and review.
        # The library groups these by uid and counts the game exactly once.
        if uid not in known:
            added.add(uid)
        if prior:
            row = (prior[0], *row[1:])
        files.append(row)
        paths[key] = (row[0], uid, '')
    existing = dict(current.execute('SELECT id,value FROM tags'))
    for uid, label in old.execute('SELECT id,value FROM tags ORDER BY id'):
        if not isinstance(uid, str) or not re.fullmatch(r'\d+-Hero-\d+-\d+', uid) or not isinstance(label, str):
            skipped += 1
            continue
        before = existing.get(uid, '')
        after = combine_tags(before, label)
        if not after.strip() or after == before:
            continue
        if len(after) > 500:
            too_long += 1
            continue
        combined += int(bool(before))
        tags.append((uid, after))
    settings = dict(current.execute('SELECT id,value FROM settings'))
    prefs = preferences(dict(old.execute('SELECT id,value FROM settings')), settings)
    folder = settings.get('replay_folder', prefs.get('replay_folder'))
    summary = dict(games=len(added), files=len(files), tags=len(tags), combined=combined,
                   conflicts=conflicts, tooLong=too_long, skipped=skipped, settings=list(prefs),
                   folder=folder, needsFolder=not folder or not Path(folder).is_dir())
    return summary, files, tags, prefs


def backup(target):
    # Use a second reader while the caller owns the write lock. This includes
    # committed WAL pages, and no writer can slip in between backup and merge.
    base = reader.database_paths()[0] / 'backups'
    base.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('merge-%Y%m%d-%H%M%S-'), dir=base))
    copy = directory / 'notebook.part'
    with closing(sqlite3.connect(target.as_uri() + '?mode=ro', uri=True)) as src, \
         closing(sqlite3.connect(copy)) as dest:
        src.backup(dest)
        if dest.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('备份校验失败，已取消合并。')
    return str(copy.rename(directory / 'notebook.sqlite'))


def merge(folder, token=None):
    target = reader.database_paths()[1]
    source = source_database(folder, target)
    with closing(reader.db()) as current, current, snapshot(source) as (old, stamps):
        current.execute('BEGIN IMMEDIATE' if token is not None else 'BEGIN')
        result, files, tags, prefs = plan(old, current)
        result['source'] = str(source)
        result['changed'] = bool(files or tags or prefs)
        if not result['changed']:
            return result
        digest = hashlib.sha256()
        for item in (str(target), stamps, reader.version(current), result, prefs, tags):
            digest.update(reader.dump(item).encode('utf8'))
        for item in files:
            digest.update(reader.dump(item).encode('utf8'))
        if token is None:
            return dict(result, token=digest.hexdigest())
        if token != digest.hexdigest():
            raise ValueError('数据已变化，请重新预览后再合并。')
        result['backup'] = backup(target)
        current.executemany('INSERT OR REPLACE INTO files(path,stamp,owner,uid,payload,error) VALUES (?,?,?,?,?,?)', files)
        current.executemany('INSERT OR REPLACE INTO tags(id,value) VALUES (?,?)', tags)
        current.executemany('INSERT INTO settings(id,value) VALUES (?,?)', prefs.items())
        reader.updated(current)
        return result
