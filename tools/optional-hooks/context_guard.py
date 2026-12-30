"""UserPromptSubmit hook: warn when the session context grows past the new-session thresholds.

Reads the hook JSON on stdin (session_id, transcript_path), measures the context size of the last
model call from the transcript tail, estimates growth per user turn, and prints a JSON reply:
  - systemMessage: a one-line warning shown to the user
  - additionalContext: an instruction for the assistant (offer or write a handoff)
Warns once per band (30 / 50 / 70 %), then on every prompt from 70 %. Silent below 30 %.
Context window: 1,000,000 tokens unless the environment variable BRAIN_CONTEXT_WINDOW says otherwise.
"""
import json
import os
import sys

BANDS = (30, 50, 70)
FRESH = 60_000          # typical context of a fresh session (instructions + tools + memory)
AUTO_COMPACT = 0.97
TAIL = 6 * 1024 * 1024  # bytes of transcript to scan
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state')


def language():
    try:
        with open(os.path.join(HERE, 'language.txt'), encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return 'en'


VI = language() == 'vi'


def read_tail(path):
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        f.seek(max(0, size - TAIL))
        data = f.read().decode('utf-8', errors='replace')
    lines = data.splitlines()
    return lines[1:] if size > TAIL else lines


def is_prompt(e):
    if e.get('type') != 'user' or e.get('isMeta') or e.get('isSidechain'):
        return False
    c = e.get('message', {}).get('content')
    if isinstance(c, str):
        return not c.startswith('<')
    if isinstance(c, list):
        return any(isinstance(b, dict) and b.get('type') == 'text' for b in c) and \
            not any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in c)
    return False


def main():
    try:
        hook = json.load(sys.stdin)
        path = hook.get('transcript_path')
        sid = hook.get('session_id', 'unknown')
        if not path or not os.path.exists(path):
            return
        ctx, model, boundaries, last_ctx = 0, '', [], 0
        for line in read_tail(path):
            if '"type":"assistant"' not in line.replace(' ', '') and '"type":"user"' not in line.replace(' ', ''):
                continue
            try:
                e = json.loads(line)
            except Exception:
                continue
            if e.get('isSidechain'):
                continue
            if e.get('type') == 'assistant':
                u = e.get('message', {}).get('usage')
                if u and e['message'].get('model') not in (None, '<synthetic>'):
                    last_ctx = (u.get('input_tokens', 0) or 0) + (u.get('cache_read_input_tokens', 0) or 0) \
                        + (u.get('cache_creation_input_tokens', 0) or 0) + (u.get('output_tokens', 0) or 0)
                    model = e['message']['model']
            elif is_prompt(e) and last_ctx:
                boundaries.append(last_ctx)
        ctx = last_ctx
        if not ctx:
            return
        window = int(os.environ.get('BRAIN_CONTEXT_WINDOW') or (200_000 if 'haiku' in model.lower() else 1_000_000))
        pct = 100 * ctx / window
        band = max([b for b in BANDS if pct >= b], default=0)
        if band == 0:
            return

        os.makedirs(STATE, exist_ok=True)
        sp = os.path.join(STATE, f'{sid}.json')
        try:
            warned = json.load(open(sp, encoding='utf-8')).get('band', 0)
        except Exception:
            warned = 0
        if band <= warned and band < 70:
            return
        json.dump({'band': band, 'ctx': ctx}, open(sp, 'w', encoding='utf-8'))

        growth = [b - a for a, b in zip(boundaries, boundaries[1:]) if b > a][-6:]
        per_turn = sum(growth) / len(growth) if growth else 0
        turns_left = int((AUTO_COMPACT * window - ctx) / per_turn) if per_turn > 0 else None
        mult = ctx / FRESH
        k, turn_k = f'{ctx / 1000:,.0f}k', f'{per_turn / 1000:,.0f}k'
        if VI:
            if ctx >= AUTO_COMPACT * window:
                left = ', đã quá ngưỡng tự nén'
            else:
                left = f', còn khoảng {max(turns_left, 1)} lượt trước khi tự nén' if turns_left is not None else ''
            head = {30: 'Nhắc', 50: 'Cảnh báo', 70: 'CẢNH BÁO'}[band]
            advice = {30: 'Xong việc hiện tại thì nên mở phiên mới.', 50: 'Nên bàn giao sau bước đang làm.',
                      70: 'Phải bàn giao ngay sau bước đang làm.'}[band]
            msg = f'{head} ngữ cảnh: {k} token ({pct:.0f}%), mỗi lượt tốn khoảng {mult:.0f} lần so với phiên mới{left}. {advice}'
            ctx_note = (f'[context-guard] Ngữ cảnh phiên này {k} token ({pct:.0f}% cửa sổ), tăng khoảng {turn_k} token mỗi lượt{left}. '
                        'Mở đầu câu trả lời bằng một dòng nhắc người dùng. '
                        + ('Làm xong bước đang dở, kiểm tra việc nền của phiên, rồi viết bàn giao theo skill handoff.'
                           if band >= 50 else 'Chưa cần bàn giao; đề nghị mở phiên mới khi xong việc hiện tại.'))
        else:
            if ctx >= AUTO_COMPACT * window:
                left = ', past the point where it compacts by itself'
            else:
                left = f', about {max(turns_left, 1)} more turn(s) before it compacts by itself' if turns_left is not None else ''
            head = {30: 'Note', 50: 'Warning', 70: 'WARNING'}[band]
            advice = {30: 'Start a new session after the current task.', 50: 'Hand off after the current step.',
                      70: 'Hand off right after the current step.'}[band]
            msg = f'{head}: context is {k} tokens ({pct:.0f}%); each turn costs about {mult:.0f} times a fresh session{left}. {advice}'
            ctx_note = (f'[context-guard] This session holds {k} tokens ({pct:.0f}% of the window) and grows about {turn_k} per turn{left}. '
                        'Open your reply with one line telling the user. '
                        + ('Finish the step in progress, check this session\'s background work, then write a handoff as the handoff skill says.'
                           if band >= 50 else 'No handoff needed yet; suggest a new session once the current task is done.'))
        # ASCII-escaped JSON: the hook's stdout is cp1252 on Windows, and raw Vietnamese text would fail to print
        sys.stdout.write(json.dumps({'systemMessage': msg,
                                     'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': ctx_note}},
                                    ensure_ascii=True) + '\n')
        sys.stdout.flush()
    except Exception as ex:  # never block the prompt, but leave a trace
        try:
            import traceback
            os.makedirs(STATE, exist_ok=True)
            with open(os.path.join(STATE, 'context_guard.log'), 'a', encoding='utf-8') as fh:
                fh.write(f'{__import__("datetime").datetime.now():%d/%m %H:%M:%S} {type(ex).__name__}: {ex}\n{traceback.format_exc()}\n')
        except Exception:
            pass


if __name__ == '__main__':
    main()
