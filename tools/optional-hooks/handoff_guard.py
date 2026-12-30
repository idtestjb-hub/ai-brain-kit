"""UserPromptSubmit hook: block "handoff" while this session still has background work running.

A session's own background work (async agents, background shell commands) reports back only to that
session, so handing off (and then archiving the old session) before it finishes loses the results.
The hook scans the session transcript for launches without a matching completion notification.
- "handoff" / "bàn giao" with work still running -> the prompt is blocked with a list of what is running.
- "handoff!" or "handoff ngay" -> allowed anyway; the assistant is told to record the running work.
Launches older than 24 h are ignored (a restarted app never reports them).
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

TRIGGER = re.compile(r'^\s*/?(handoff|bàn giao)\b', re.I)
FORCE = re.compile(r'^\s*/?(handoff!|handoff ngay|bàn giao ngay)', re.I)
LAUNCH = [
    (re.compile(r'running in background with ID: ([A-Za-z0-9_-]+)'), 'command'),
    (re.compile(r'moved to the background \(ID: ([A-Za-z0-9_-]+)\)'), 'command'),
]
ASYNC_AGENT = re.compile(r'Async agent launched successfully.*?agentId: ([a-z0-9]+)', re.S)
NOTE = re.compile(r'<task-id>([A-Za-z0-9_-]+)</task-id>.*?<status>([a-z_]+)</status>', re.S)
STOPPED = re.compile(r'Successfully stopped task: ([A-Za-z0-9_-]+)')   # TaskStop result; no notification follows it
DESC = re.compile(r'"description"\s*:\s*"([^"]{1,80})"')
STALE = timedelta(hours=24)
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state')


def language():
    try:
        with open(os.path.join(HERE, 'language.txt'), encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return 'en'


VI = language() == 'vi'


def texts(content):
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for b in content:
            if isinstance(b, dict):
                if b.get('type') == 'text':
                    yield b.get('text', '')
                elif b.get('type') == 'tool_result':
                    yield from texts(b.get('content'))


def running_tasks(path):
    launched, done, descs = {}, set(), {}
    last_desc = {}
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if 'background' not in line and 'agentId' not in line and 'task-notification' not in line \
                    and '"tool_use"' not in line and 'stopped task' not in line:
                continue
            try:
                e = json.loads(line)
            except Exception:
                continue
            t = e.get('type')
            msg = e.get('message', {}) if isinstance(e.get('message'), dict) else {}
            if t == 'assistant':
                for b in msg.get('content') or []:
                    if isinstance(b, dict) and b.get('type') == 'tool_use':
                        d = (b.get('input') or {}).get('description')
                        if d:
                            last_desc[b.get('id')] = d
            if t == 'user':
                for b in msg.get('content') or []:
                    if isinstance(b, dict) and b.get('type') == 'tool_result':
                        for txt in texts(b.get('content')):
                            found = [(m.group(1), kind) for rx, kind in LAUNCH for m in rx.finditer(txt)]
                            found += [(m.group(1), 'agent') for m in ASYNC_AGENT.finditer(txt)]
                            for tid, kind in found:
                                launched.setdefault(tid, (e.get('timestamp'), kind))
                                descs.setdefault(tid, last_desc.get(b.get('tool_use_id'), ''))
            for m in NOTE.finditer(line):
                if m.group(2) in ('completed', 'failed', 'killed', 'stopped', 'cancelled', 'error'):
                    done.add(m.group(1))
            done.update(STOPPED.findall(line))
    now = datetime.now(timezone.utc)
    out = []
    for tid, (ts, kind) in launched.items():
        if tid in done:
            continue
        try:
            started = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        except Exception:
            continue
        if now - started > STALE:
            continue
        mins = int((now - started).total_seconds() // 60)
        out.append((kind, descs.get(tid) or tid, mins))
    return out


FORMAT = ('Viết bàn giao theo skill handoff và mục bàn giao trong AGENTS.md. Viết từ những gì đã biết, không đọc lại file dài.' if VI else
          'Write the handoff as the handoff skill and the handoff section of AGENTS.md say. Write from what you already know; do not re-read long files.')
KIND = {'command': 'lệnh chạy nền' if VI else 'background command', 'agent': 'agent chạy nền' if VI else 'background agent'}


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=True) + '\n')   # ASCII: hook stdout is cp1252 on Windows
    sys.stdout.flush()


def main():
    try:
        hook = json.load(sys.stdin)
        prompt = hook.get('prompt') or ''
        path = hook.get('transcript_path')
        if not TRIGGER.match(prompt) or not path or not os.path.exists(path):
            return
        tasks = running_tasks(path)
        n = len(tasks)
        listing = '; '.join(f'{KIND[k]} "{d}" ({m} {"phút" if VI else "min"})' for k, d, m in tasks)
        if not tasks:
            note = ('Không có việc nền nào của phiên này đang chạy. Vẫn kiểm tra việc chạy bên ngoài và file sửa dở. ' if VI else
                    'No background work of this session is running. Still check outside jobs and half-edited files. ')
            emit({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': '[handoff-guard] ' + note + FORMAT}})
            return
        if FORCE.match(prompt):
            emit({'systemMessage': (f'Bàn giao dù còn {n} việc nền đang chạy. Giữ phiên này mở cho tới khi chúng xong.' if VI else
                                    f'Handing off with {n} background task(s) still running. Keep this session open until they finish.'),
                  'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': '[handoff-guard] ' + (
                      f'Người dùng muốn bàn giao dù còn việc nền: {listing}. Ghi chúng vào file bàn giao và dặn giữ phiên cũ mở. ' if VI else
                      f'The user wants the handoff although work is still running: {listing}. List it in the handoff and say the old session must stay open. ') + FORMAT}})
            return
        emit({'decision': 'block', 'reason': (
            f'Chưa nên bàn giao: phiên này còn {n} việc nền đang chạy: {listing}. Kết quả chỉ quay về phiên này. '
            'Chờ xong rồi nhắn lại "bàn giao", hoặc nhắn "handoff!" để vẫn bàn giao (phiên cũ phải giữ mở).' if VI else
            f'Not yet: this session still has {n} background task(s) running: {listing}. Their results come back only to this session. '
            'Send "handoff" again when they are done, or "handoff!" to hand off anyway (keep the old session open).')})
    except Exception as ex:
        try:
            os.makedirs(STATE, exist_ok=True)
            with open(os.path.join(STATE, 'handoff_guard.log'), 'a', encoding='utf-8') as fh:
                fh.write(f'{datetime.now():%d/%m %H:%M:%S} {type(ex).__name__}: {ex}\n')
        except Exception:
            pass


if __name__ == '__main__':
    main()
