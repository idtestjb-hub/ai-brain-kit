"""Moves what the brain does not sync to a new machine: conversation history, plugins, settings, scheduled tasks and the
desktop app's session list. Run through brain.py (move-export, move-import, move-cleanup) or move-machine.ps1.
Python 3.8+, standard library only. Same operating system on both sides.

The package is one .tgz plus manifest.json. It holds whole conversations, so treat it like the conversations themselves.
Only the items listed below are packed, and only they are accepted when unpacking. Sign-in files never travel.
This relies on how the assistant and its app store their data today; an update of either can change that.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time

IS_WIN = sys.platform == 'win32'
FORMAT = 1
FOLDER_ID = 'ai-move'
ARCHIVE = 'brain-move.tgz'
CONFIG_ITEMS = ('projects', 'file-history', 'scheduled-tasks', 'plugins', 'plans', 'todos', 'tasks', 'uploads',
                'output-styles', 'personal-memory', 'history.jsonl', 'keybindings.json', 'settings.json')
APP_ITEMS = ('claude-code-sessions', 'side-session-notes', 'scratch-workspaces', 'local-agent-mode-sessions', 'git-shadow',
             'claude_desktop_config.json', 'git-worktrees.json', 'ccd-session-presets.json')
NEVER = ('.credentials.json',)     # at any depth
SYNCED = ('CLAUDE.md', 'rules', 'skills', 'agents', 'commands', 'handoffs', 'hooks')
# Made again by the assistant or this kit, or tied to this machine (sign-ins, locks): not worth a line in the report.
REBUILT = ('.credentials.json', '.claude.json', '.stfolder', '.stignore', '.stversions', 'cache', 'daemon', 'debug', 'downloads', 'ide',
           'session-env', 'sessions', 'shell-snapshots', 'spares', 'state', 'statsig', 'telemetry', 'stats-cache.json',
           'mcp-needs-auth-cache.json', 'run_shared_hook.py', 'personal_memory_hook.py')
MERGED = {'config/settings.json', 'config/history.jsonl', 'app/claude_desktop_config.json', 'app/git-worktrees.json',
          'app/ccd-session-presets.json'}


# ---- small helpers -----------------------------------------------------------------------

def lp(p):
    """Windows: the form that also takes paths over 260 characters."""
    p = os.path.abspath(p)
    if IS_WIN and not p.startswith('\\\\'):
        return '\\\\?\\' + p
    return p


def is_link(p):
    # Not every reparse point is a link: compressed and cloud files have the attribute too.
    if os.path.islink(p):
        return True
    if IS_WIN:
        try:
            return os.lstat(p).st_reparse_tag == 0xA0000003   # junction
        except (OSError, AttributeError):
            return False
    return False


def same(a, b):
    return os.path.normcase(a) == os.path.normcase(b)


def encode_dir(path):
    """The folder name the assistant uses for a working folder: every non letter/digit becomes '-'."""
    return ''.join(c if re.match(r'[A-Za-z0-9]', c) else ('--' if ord(c) > 0xFFFF else '-') for c in path)


def sha256(path):
    h = hashlib.sha256()
    with open(lp(path), 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def gb(n):
    return '%.2f GB' % (n / 1e9) if n >= 1e8 else '%.1f MB' % (n / 1e6)


def app_dir(home, real):
    """The desktop app's data folder. It moved between versions, so look for the config.json used last."""
    if IS_WIN:
        local, roam = os.path.join(home, 'AppData', 'Local'), os.path.join(home, 'AppData', 'Roaming')
        if real:
            local, roam = os.environ.get('LOCALAPPDATA', local), os.environ.get('APPDATA', roam)
        cand = glob.glob(os.path.join(glob.escape(local), 'Claude-Data', 'claude_*'))
        cand += glob.glob(os.path.join(glob.escape(local), 'Packages', 'Claude_*', 'LocalCache', 'Roaming', 'Claude'))
        cand.append(os.path.join(roam, 'Claude'))
    else:
        cand = [os.path.join(home, 'Library', 'Application Support', 'Claude')]
    cand = [c for c in cand if os.path.isfile(os.path.join(c, 'config.json'))]
    return max(cand, key=lambda c: os.path.getmtime(os.path.join(c, 'config.json'))) if cand else None


def accounts(app):
    out = set()
    with open(os.path.join(app, 'config.json'), encoding='utf-8-sig') as f:
        u = json.load(f).get('lastKnownAccountUuid')
    if u:
        out.add(u)
    s = os.path.join(app, 'claude-code-sessions')
    if os.path.isdir(s):
        out |= {e.name for e in os.scandir(s) if e.is_dir()}
    return sorted(out)


def app_running():
    if IS_WIN:
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq claude.exe', '/NH'], capture_output=True, creationflags=0x08000000)
        return b'claude.exe' in r.stdout.lower()
    return subprocess.run(['pgrep', '-ix', 'claude'], capture_output=True).returncode == 0


def check_closed(b, real):
    if real and app_running():
        raise b.BrainError('The assistant is still running. Close it everywhere (the app, also its tray or menu bar icon, and '
                           'any terminal), then run this from a separate window.')


# ---- export -------------------------------------------------------------------------------

def first_cwd(folder):
    for e in os.scandir(folder):
        if not e.name.endswith('.jsonl') or not e.is_file():
            continue
        with open(e.path, 'rb') as f:
            for n, line in enumerate(f):
                if n > 200:
                    break
                if b'"cwd"' in line:
                    try:
                        c = json.loads(line.decode('utf-8', 'replace')).get('cwd')
                    except (ValueError, AttributeError):
                        continue
                    if c:
                        return c
    return None


def walk_items(root, items, skip_dirs):
    """Yields (full path, relative path, is_dir) and reports links as (path, rel, None). Links are never followed."""
    for it in items:
        top = lp(os.path.join(root, it))
        if not os.path.lexists(top):
            continue
        if is_link(top):
            yield top, it, None
            continue
        if not os.path.isdir(top):
            yield top, it, False
            continue
        for r, dn, fn in os.walk(top):
            rel = it + r[len(top):].replace('\\', '/')
            yield r, rel, True
            keep = []
            for d in sorted(dn):
                full = os.path.join(r, d)
                if any(same(full, s) for s in skip_dirs):
                    continue
                if is_link(full):
                    yield full, rel + '/' + d, None
                else:
                    keep.append(d)
            dn[:] = keep
            for f in sorted(fn):
                if f.lower() in NEVER:
                    continue
                full = os.path.join(r, f)
                yield full, rel + '/' + f, None if is_link(full) else False


def cmd_export(b, a):
    P = b.Paths(a.home_root)
    real = not a.home_root
    B = b.read_brain_json(P.brain_json)
    if not B:
        raise b.BrainError('This machine has no brain. Install the kit first.')
    out = os.path.abspath(a.folder or P.state + '-move')
    app = app_dir(P.home, real)
    if not a.dry_run:
        check_closed(b, real)
    st = dev = None
    if a.peer_name:
        st, _, _ = b.connect_api(P)
        dev = [d for d in b.peers_of(st) if d['name'].lower() == a.peer_name.lower()]
        if len(dev) != 1:
            raise b.BrainError("No single paired machine is called '%s'. Paired: %s" % (
                a.peer_name, ', '.join(d['name'] for d in b.peers_of(st)) or 'none'))
    if os.path.exists(os.path.join(out, 'manifest.json')) and not a.dry_run:
        raise b.BrainError('There is already a package in %s. Clean up first.' % out)

    b.step('Look at what to pack')
    mem = lp(os.path.realpath(B['memoryDir'])), lp(B['memoryDir'])
    plan, links, seen = [], [], {}
    for part, root, items in (('config', P.config, CONFIG_ITEMS), ('app', app, APP_ITEMS)):
        if not root:
            print('  app      not found on this machine: only the history and settings move')
            continue
        n = size = 0
        for full, rel, isdir in walk_items(root, items, mem):
            if isdir is None:
                links.append(part + '/' + rel)
                continue
            plan.append((full, part + '/' + rel, isdir))
            if not isdir:
                n += 1
                size += os.path.getsize(full)
        seen[part] = (n, size)
        print('  %-8s %d files, %s  (%s)' % (part, n, gb(size), root))
    for l in links:
        print('  link, not packed: %s' % l)
    rest = [e for e in sorted(os.scandir(P.config), key=lambda e: e.name.lower())
            if e.name not in CONFIG_ITEMS + SYNCED + REBUILT and not re.match(r'\.last-|daemon\.|settings\.json\.', e.name)]
    if rest:
        print('  In %s but NOT packed. Copy what you need yourself:' % P.config)
        for e in rest:
            size = 0
            if is_link(e.path):
                print('      %s (link)' % e.name)
                continue
            for r, _dn, fn in os.walk(lp(e.path)):
                size += sum(os.path.getsize(os.path.join(r, f)) for f in fn if os.path.isfile(os.path.join(r, f)))
            print('      %s (%s)' % (e.name, gb(size or os.path.getsize(lp(e.path)))))
    total = sum(v[1] for v in seen.values())
    longest = max([len(f) - 4 * IS_WIN for f, _r, _d in plan] or [0])
    if a.dry_run:
        print('DRY RUN: nothing was written. The package would go to %s' % out)
        return 0

    os.makedirs(out, mode=0o700, exist_ok=True)
    if shutil.disk_usage(out).free < total * 1.05:
        raise b.BrainError('Not enough free space for the package in %s (up to %s).' % (out, gb(total)))
    b.step('Pack')
    projects = {}
    pr = lp(os.path.join(P.config, 'projects'))
    if os.path.isdir(pr):
        for e in os.scandir(pr):
            if e.is_dir() and not is_link(e.path):
                c = first_cwd(e.path)
                if c:
                    projects[e.name] = c

    def anon(ti):
        ti.uname = ti.gname = ''
        ti.uid = ti.gid = 0
        return ti
    tmp, errors = os.path.join(out, ARCHIVE + '.part'), []
    with tarfile.open(lp(tmp), 'w:gz', compresslevel=1, format=tarfile.PAX_FORMAT) as tf:
        for full, rel, _d in plan:
            try:
                tf.add(full, arcname=rel, recursive=False, filter=anon)
            except OSError as e:
                errors.append('%s: %s' % (rel, e))
                if not isinstance(e, (PermissionError, FileNotFoundError)):
                    break      # the archive itself may be damaged
    if errors:
        os.remove(lp(tmp))
        raise b.BrainError('%d file(s) could not be packed; no package was made. First ones:\n  %s' % (len(errors), '\n  '.join(errors[:10])))
    arc = os.path.join(out, ARCHIVE)
    os.replace(lp(tmp), lp(arc))
    man = {'format': FORMAT, 'kitName': P.ed['kitName'], 'created': b.now('%Y-%m-%dT%H:%M:%S'), 'os': sys.platform,
           'home': P.home, 'stateDirName': P.ed['stateDirName'], 'workFolder': B['workFolder'], 'appDir': app,
           'accounts': accounts(app) if app else [], 'projects': projects, 'longestPath': longest,
           'files': sum(v[0] for v in seen.values()), 'bytes': total, 'links': links,
           'archive': {'file': ARCHIVE, 'bytes': os.path.getsize(lp(arc)), 'sha256': sha256(arc)}}
    b.write_utf8(os.path.join(out, 'manifest.json'), json.dumps(man, indent=1, ensure_ascii=False))
    print('  %s, %d files' % (gb(man['archive']['bytes']), man['files']))
    if dev:
        share(b, st, out, dev[0], 'sendonly')
        print('  %s receives it over Tailscale. There, run the import with this machine\'s name.' % dev[0]['name'])
    print('\nPackage: %s' % out)
    print('It holds your whole conversation history, and any keys you keep in settings. Keep it private: do not put it in cloud '
          'storage or send it through a chat. Clean up on both machines when the new one works.')
    print('Do not open the app on this machine again: its scheduled tasks would run on both.')
    return 0


def share(b, st, folder, dev, kind):
    if any(f['id'] == FOLDER_ID for f in st.call('GET', '/rest/config/folders')):
        raise b.BrainError('A move is already being shared. Clean up first.')
    st.call('POST', '/rest/config/folders', {
        'id': FOLDER_ID, 'label': 'AI - move (temporary)', 'path': folder, 'type': kind,
        'devices': [{'deviceID': st.my_id()}, {'deviceID': dev['deviceID']}],
        'fsWatcherEnabled': False, 'rescanIntervalS': 300})


# ---- paths of the old machine -> paths of this one --------------------------------------------------

class Mapper(object):
    """Rewrites paths. All pairs are tried in one pass, longest first, so a result is never mapped again."""

    def __init__(self, pairs, win):
        self.win = win
        self.pairs = sorted([(o.rstrip('\\/'), n.rstrip('\\/')) for o, n in pairs if o.rstrip('\\/') != n.rstrip('\\/')],
                            key=lambda p: -len(p[0]))
        self.hits = 0
        alts, self.new = [], []
        end = r'(?![\w-]|\.\w)'
        for o, n in self.pairs:
            seg = [re.escape(x) for x in re.split(r'[\\/]', o)]
            i = len(self.new)
            if win:
                # C:\a\b as it is, escaped once or more inside JSON, or with forward slashes; and Git Bash's /c/a/b
                sep = r'(?P<s%d>\\{1,8}|/)' % i
                alts.append(r'(?P<m%d>(?<![A-Za-z0-9])%s%s%s)%s' % (i, seg[0], sep, (r'(?P=s%d)' % i).join(seg[1:]), end))
                self.new.append(re.split(r'[\\/]', n))
                if re.match(r'^[A-Za-z]\\:$|^[A-Za-z]:$', seg[0]):
                    alts.append(r'(?P<m%d>(?<![\w./-])/%s/%s)%s' % (i + 1, seg[0][0], '/'.join(seg[1:]), end))
                    self.new.append('/' + n[0].lower() + n[2:].replace('\\', '/'))
            else:
                alts.append(r'(?P<m%d>(?<![\w.-])%s)%s' % (i, '/'.join(seg), end))
                self.new.append(n)
        self.rx = re.compile('|'.join(alts), re.IGNORECASE if win else 0) if alts else None

    def _one(self, m):
        i = int(m.lastgroup[1:]) if m.lastgroup[0] == 'm' else next(k for k in range(len(self.new)) if m.group('m%d' % k))
        n = self.new[i]
        r = n if isinstance(n, str) else m.group('s%d' % i).join(n)
        self.hits += r != m.group(0)
        return r

    def text(self, t):
        return self.rx.sub(self._one, t) if self.rx else t

    def folder(self, name, cwd):
        """New name for a projects/<encoded working folder> folder."""
        if cwd and encode_dir(cwd).lower() == name.lower():
            return encode_dir(self.text(cwd))
        for o, n in self.pairs:
            e = encode_dir(o)
            head = name[:len(e)]
            if (head.lower() == e.lower() if self.win else head == e) and name[len(e):len(e) + 1] in ('', '-'):
                return encode_dir(n) + name[len(e):]
        return name

    def jsonl(self, line, keys=(b'cwd', b'relocatedCwd', b'project')):
        """Only top-level path fields change. What was said stays exactly as it was: signed parts must not be touched."""
        if not self.rx or not any(b'"' + k + b'"' in line for k in keys):
            return line
        try:
            j = json.loads(line.decode('utf-8'))
        except ValueError:
            return line
        if not isinstance(j, dict):
            return line
        for k in keys:
            k = k.decode()
            v = j.get(k)
            if not isinstance(v, str):
                continue
            w = self.text(v)
            if w == v:
                continue
            j[k] = w
            old = ('"%s":%s' % (k, json.dumps(v, ensure_ascii=False))).encode('utf-8', 'surrogatepass')
            new = ('"%s":%s' % (k, json.dumps(w, ensure_ascii=False))).encode('utf-8', 'surrogatepass')
            if line.count(old) == 1:
                line = line.replace(old, new)
            else:      # the same text occurs twice: write the whole line from its parsed form
                line = json.dumps(j, separators=(',', ':')).encode('ascii') + b'\n'
        return line


# ---- merging: what this machine already has wins ----------------------------------------------------

def add_missing(dst, src):
    for k, v in src.items():
        if k not in dst:
            dst[k] = v
        elif isinstance(dst[k], dict) and isinstance(v, dict):
            add_missing(dst[k], v)
        elif isinstance(dst[k], list) and not dst[k] and isinstance(v, list):
            dst[k] = v


def union(mine, theirs, key=lambda x: x):
    have = [key(x) for x in mine]
    return mine + [x for x in theirs if key(x) not in have]


def merge_settings(b, mine, old, old_state):
    b.strip_kit_settings(old, old_state, any_home=True)     # they start programs by the old machine's paths
    for k in ('allow', 'deny', 'ask', 'additionalDirectories'):
        o, m = old.get('permissions', {}).get(k), mine.get('permissions', {}).get(k)
        if o and m:
            mine['permissions'][k] = union(m, o)
    for ev, groups in (old.get('hooks') or {}).items():
        hooks = mine.setdefault('hooks', {})
        hooks[ev] = union(hooks.get(ev, []), groups)
    add_missing(mine, old)
    return mine


def merge_desktop(mine, old):
    op = old.get('preferences') or {}
    for k in ('chromeExtension', 'remoteToolsDeviceName'):      # these belong to the old machine
        op.pop(k, None)
    oe = op.get('epitaxyPrefs') or {}
    oe.pop('desktop-frame.paneStore.v1', None)
    theirs = oe.pop('dframe-group-scopes', None) or {}
    add_missing(mine, old)
    if theirs:
        # sidebar groups: groups by id, this machine's placement first, then the rest of the old machine's
        scopes = mine.setdefault('preferences', {}).setdefault('epitaxyPrefs', {}).setdefault('dframe-group-scopes', {})
        for name, t in theirs.items():
            if name not in scopes:
                scopes[name] = t
                continue
            m = scopes[name]
            m['groups'] = union(m.get('groups') or [], t.get('groups') or [], lambda g: g.get('id'))
            order = m.setdefault('order', {})
            for g, ids in (t.get('order') or {}).items():
                order[g] = union(order.get(g) or [], ids)
            add_missing(m, t)
    return mine


def merge_json(b, rel, mine, old, old_state):
    if rel == 'config/settings.json':
        return merge_settings(b, mine, old, old_state)
    if rel == 'app/claude_desktop_config.json':
        return merge_desktop(mine, old)
    if rel.endswith('/archived-sessions.idx'):
        mine['archived'] = union(mine.get('archived') or [], old.get('archived') or [])
        return mine
    if rel.endswith('/scheduled-tasks.json'):
        mine['scheduledTasks'] = union(mine.get('scheduledTasks') or [], old.get('scheduledTasks') or [], lambda t: t.get('id'))
    add_missing(mine, old)
    return mine


# ---- import -------------------------------------------------------------------------------

def member_ok(name):
    p = name.split('/')
    if '\\' in name or ':' in name.split('/')[0] or any(x in ('', '.', '..') for x in p) or len(p) < 2:
        return False
    if IS_WIN and any(':' in x for x in p):
        return False
    return p[1] in {'config': CONFIG_ITEMS, 'app': APP_ITEMS}.get(p[0], ()) and p[-1].lower() not in NEVER


class Importer(object):
    def __init__(self, b, P, B, app, man, mapper, dry):
        self.b, self.man, self.map, self.dry = b, man, mapper, dry
        self.root = {'config': P.config, 'app': app}
        self.old_state = man['home'].rstrip('\\/') + ('\\' if IS_WIN else '/') + man['stateDirName']
        self.memory = [os.path.normcase(os.path.abspath(x)) for x in (B['memoryDir'], os.path.realpath(B['memoryDir']))]
        self.backup = os.path.join(P.backups, 'before-move-import-' + b.now('%Y-%m-%d_%H%M%S'))
        self.n = {k: 0 for k in ('new', 'replaced', 'kept', 'same', 'merged', 'skipped')}
        self.links, self.notes = {}, []

    def target(self, name):
        """Where a package entry belongs here, or None when it must not be written."""
        p = name.split('/')
        if p[:2] == ['config', 'projects'] and len(p) > 2:
            p[2] = self.map.folder(p[2], self.man['projects'].get(p[2]))
        root = self.root[p[0]]
        dst = os.path.join(root, *p[1:])
        low = os.path.normcase(os.path.abspath(dst))
        if any(low == m or low.startswith(m + os.sep) for m in self.memory):
            return None      # the shared memory arrives by sync
        d = os.path.dirname(dst)
        while len(d) > len(root):       # never write through a link to somewhere else
            if d not in self.links:
                self.links[d] = is_link(lp(d))
            if self.links[d]:
                return None
            d = os.path.dirname(d)
        return dst

    def save(self, name, dst, mtime, mode, chunks, keep_old):
        if self.dry:
            for _ in chunks:
                pass
            return
        os.makedirs(lp(os.path.dirname(dst)), exist_ok=True)
        tmp = lp(dst + '.move-part')
        with open(tmp, 'wb') as f:
            for c in chunks:
                f.write(c)
        if keep_old:
            bk = os.path.join(self.backup, *name.split('/'))
            os.makedirs(lp(os.path.dirname(bk)), exist_ok=True)
            shutil.copy2(lp(dst), lp(bk))
            os.chmod(lp(dst), 0o600)
        os.utime(tmp, (mtime, mtime))
        if not IS_WIN:
            os.chmod(tmp, mode & 0o777)
        os.replace(tmp, lp(dst))

    def mapped_text(self, name, raw):
        try:
            t = raw.decode('utf-8')
            u = self.map.text(t)
            if u != t:
                json.loads(u.lstrip('\ufeff'))
            return u.encode('utf-8')
        except ValueError:
            self.notes.append('left as it was (not readable as JSON): ' + name)
            return raw

    def member(self, tf, m):
        name = m.name
        if not member_ok(name) or not (m.isdir() or m.isfile()):
            self.n['skipped'] += 1
            self.notes.append('not accepted: ' + name)
            return
        dst = self.target(name)
        if dst is None:
            self.n['skipped'] += 1
            return
        if m.isdir():
            if not self.dry:
                os.makedirs(lp(dst), exist_ok=True)
            return
        src = tf.extractfile(m)
        there = os.path.lexists(lp(dst))
        if there and (is_link(lp(dst)) or os.path.isdir(lp(dst))):
            self.n['skipped'] += 1
            self.notes.append('something else is in its place: ' + dst)
            return
        in_sessions = name.startswith('app/claude-code-sessions/')
        if name in MERGED or (in_sessions and name.endswith(('/scheduled-tasks.json', '/archived-sessions.idx'))):
            return self.merge(name, dst, src.read(), m, there)
        if there:
            d = os.path.getmtime(lp(dst)) - m.mtime
            if d > -2:       # this machine's file is as new or newer
                self.n['same' if d < 2 else 'kept'] += 1
                return
        self.n['replaced' if there else 'new'] += 1
        if name.startswith('config/projects/') and name.endswith('.jsonl'):
            chunks = (self.map.jsonl(line) for line in src)
        elif name.endswith('.json') and (name.startswith(('app/', 'config/projects/')) or
                                         (name.startswith('config/plugins/') and name.count('/') == 2)):
            chunks = [self.mapped_text(name, src.read())]
        else:
            chunks = iter(lambda: src.read(1 << 20), b'')
        self.save(name, dst, m.mtime, m.mode, chunks, there)

    def merge(self, name, dst, raw, m, there):
        self.n['merged'] += 1
        cur = None
        if there:
            with open(lp(dst), 'rb') as f:
                cur = f.read()
        if name == 'config/history.jsonl':
            old = [self.map.jsonl(x) for x in raw.splitlines(True)]
            new = (cur or b'').splitlines(True)
            have = set(new)
            out = b''.join([x if x.endswith(b'\n') else x + b'\n' for x in old if x not in have] + new)
        else:
            try:
                old = json.loads(self.mapped_text(name, raw).decode('utf-8-sig'))
                mine = json.loads(cur.decode('utf-8-sig')) if cur else {}
                out = json.dumps(merge_json(self.b, name, mine, old, self.old_state), indent=2, ensure_ascii=False).encode('utf-8')
            except (ValueError, AttributeError, TypeError) as e:
                self.notes.append('not merged, this machine\'s file is unchanged: %s (%s)' % (name, e))
                self.n['merged'] -= 1
                self.n['skipped'] += 1
                return
        if out != cur:
            self.save(name, dst, time.time(), m.mode, [out], there)


def wait_for_package(b, folder, minutes):
    end = time.time() + minutes * 60
    man, last = os.path.join(folder, 'manifest.json'), None
    while True:
        if os.path.isfile(man):
            with open(man, encoding='utf-8') as f:
                M = json.load(f)
            arc = os.path.join(folder, ARCHIVE)
            if os.path.isfile(arc) and os.path.getsize(arc) == M['archive']['bytes']:
                return M
            msg = '  waiting for the package (%s)' % gb(M['archive']['bytes'])
        else:
            msg = '  waiting for the other machine'
        if time.time() >= end:
            raise b.BrainError('No complete package in %s%s.' % (folder, ' yet. Run this again later; it goes on from there' if minutes else ''))
        if msg != last:
            print(msg, flush=True)
            last = msg
        time.sleep(5)


def cmd_import(b, a):
    P = b.Paths(a.home_root)
    real = not a.home_root
    B = b.read_brain_json(P.brain_json)
    if not B:
        raise b.BrainError('Join this machine to your brain first (Setup > Join), then run this.')
    if not a.dry_run:
        check_closed(b, real)
    folder = os.path.abspath(a.folder or P.state + '-move')
    if a.peer_name:
        st, _, _ = b.connect_api(P)
        cur = [f for f in st.call('GET', '/rest/config/folders') if f['id'] == FOLDER_ID]
        if cur:
            folder = cur[0]['path']
        else:
            dev = [d for d in b.peers_of(st) if d['name'].lower() == a.peer_name.lower()]
            if len(dev) != 1:
                raise b.BrainError("No single paired machine is called '%s'. Paired: %s" % (
                    a.peer_name, ', '.join(d['name'] for d in b.peers_of(st)) or 'none'))
            os.makedirs(folder, mode=0o700, exist_ok=True)
            share(b, st, folder, dev[0], 'receiveonly')
    b.step('Check the package in %s' % folder)
    M = wait_for_package(b, folder, a.wait_minutes if a.peer_name else 0)
    if M.get('format') != FORMAT:
        raise b.BrainError('This package was made by a newer kit. Update the kit on this machine.')
    if M['os'] != sys.platform:
        raise b.BrainError('The package comes from another operating system. Moving works from Windows to Windows and from Mac to Mac.')
    arc = os.path.join(folder, ARCHIVE)
    if M['archive']['file'] != ARCHIVE or sha256(arc) != M['archive']['sha256']:
        raise b.BrainError('The package is damaged (checksum differs). Copy it again.')
    print('  complete: %d files, %s, packed %s' % (M['files'], gb(M['bytes']), M['created']))
    app = app_dir(P.home, real)
    if M['appDir'] and not a.skip_app:
        if not app:
            raise b.BrainError('The desktop app is not set up here. Install it, sign in once, close it, then run this again. '
                               'Or leave the app\'s data out with the skip-app option.')
        if not set(M['accounts']) & set(accounts(app)):
            raise b.BrainError('The app here is signed in with another account than on the old machine. Sign in with the same one, '
                               'close the app, then run this again.')
    if shutil.disk_usage(P.home).free < M['bytes'] * 1.1:
        raise b.BrainError('Not enough free space: about %s is needed.' % gb(M['bytes'] * 1.1))
    if IS_WIN and M['longestPath'] + len(P.home) - len(M['home']) > 259:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\FileSystem') as k:
                on = winreg.QueryValueEx(k, 'LongPathsEnabled')[0] == 1
        except OSError:
            on = False
        if not on:
            print('  note: some paths are longer than 260 characters and Windows has long paths turned off on this PC. The files are '
                  'written, but some programs may not open them. An administrator can turn on "Enable Win32 long paths".')

    # ---- old paths -> new paths
    pairs = [(M['home'], P.home)]
    home_only = Mapper(pairs, IS_WIN)
    if app and M['appDir']:
        pairs.append((M['appDir'], app))
    ow, nw = M['workFolder'], B['workFolder']
    if not os.path.isdir(home_only.text(ow)) and home_only.text(ow).rstrip('\\/') != nw.rstrip('\\/'):
        pairs.append((ow, nw))       # the main work folder is somewhere else on this machine
    mp = Mapper(pairs, IS_WIN)
    b.step('Paths')
    for o, n in mp.pairs:
        print('  %s -> %s' % (o, n))
    if not mp.pairs:
        print('  the same on both machines')

    b.step('Unpack' + (' (DRY RUN)' if a.dry_run else ''))
    im = Importer(b, P, B, app if not a.skip_app else None, M, mp, a.dry_run)
    errors = []
    with tarfile.open(lp(arc), 'r:gz') as tf:
        for m in tf:
            if im.root['app'] is None and m.name.startswith('app/'):
                continue
            try:
                im.member(tf, m)
            except OSError as e:
                errors.append('%s: %s' % (m.name, e))
    print('  new %(new)d, replaced by a newer one %(replaced)d, kept because this machine\'s is newer %(kept)d, already here '
          '%(same)d, merged %(merged)d, not taken %(skipped)d' % im.n)
    print('  paths rewritten: %d' % mp.hits)
    for x in im.notes[:20]:
        print('  note: ' + x)
    if len(im.notes) > 20:
        print('  note: and %d more' % (len(im.notes) - 20))
    if errors:
        raise b.BrainError('%d file(s) failed; the rest is in place. Fix the cause and run this again. First ones:\n  %s'
                           % (len(errors), '\n  '.join(errors[:10])))
    if a.dry_run:
        print('DRY RUN: nothing was changed.')
        return 0
    if os.path.isdir(im.backup):
        print('  files that were changed are kept in %s' % im.backup)
    print('\nDone. Next:')
    for i, x in enumerate((
            'Register the shared hooks here (Setup > shared hooks); the old machine\'s entries were left out.',
            'Open the app, check the session list and open an old session. Sign in to your connectors again.',
            'Check the scheduled tasks in the app. They run on both machines if you open the app on the old one.',
            'When all works: clean up on both machines, then take the old one out (remove-peer, retire).'), 1):
        print('  %d. %s' % (i, x))
    return 0


# ---- cleanup --------------------------------------------------------------------------------

def cmd_cleanup(b, a):
    P = b.Paths(a.home_root)
    folder = os.path.abspath(a.folder or P.state + '-move')
    B = b.read_brain_json(P.brain_json)
    port = int((B or {}).get('guiPort') or 8384)
    if B and b.gui_up(port):
        st = b.St(P.st_home, port)
        for f in st.call('GET', '/rest/config/folders'):
            if f['id'] == FOLDER_ID:
                folder = f['path']
                st.call('DELETE', '/rest/config/folders/' + FOLDER_ID)
                print('Stopped sharing the package.')
    elif os.path.isdir(os.path.join(folder, '.stfolder')):
        raise b.BrainError('Syncthing is not running, and it may still share the package. Start it first, then run this again.')
    for n in ('manifest.json', ARCHIVE, ARCHIVE + '.part'):
        p = os.path.join(folder, n)
        if os.path.isfile(p):
            os.remove(p)
            print('Deleted %s' % p)
    mark = os.path.join(folder, '.stfolder')
    if os.path.isdir(mark):
        shutil.rmtree(mark)
    if os.path.isdir(folder):
        if os.listdir(folder):
            print('Other files are in %s; left as they are.' % folder)
        else:
            for n in range(20):      # Syncthing can hold the folder for a minute or so after it stops sharing it
                try:
                    os.rmdir(folder)
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                print('The package is deleted. Syncthing still holds the empty folder %s: run this again in a few '
                      'minutes, or delete it yourself.' % folder)
    print('Clean.')
    return 0
