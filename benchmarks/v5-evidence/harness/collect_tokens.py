import argparse
import json
from datetime import datetime
from pathlib import Path

BRAIN_ROOT = Path('/Users/nazukimio/.gemini/antigravity/brain')
PRICING_PATH = Path(__file__).resolve().with_name('pricing.json')


def match_pricing(model_name, models_cfg):
    for prefix, rates in models_cfg.items():
        if model_name.startswith(prefix):
            return prefix, rates
    return None, None


def parse_ts(raw):
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def parse_transcript(conv_id, models_cfg, cutoff_dt=None):
    path = BRAIN_ROOT / conv_id / '.system_generated/logs/transcript.jsonl'
    if not path.is_file():
        raise FileNotFoundError(f'Missing transcript for {conv_id}: {path}')

    def empty_bucket():
        return {'input_tokens': 0, 'cache_read_tokens': 0, 'output_tokens': 0, 'invocations': 0, 'cost_usd': 0.0}

    by_model = {}
    before_by_model = {}
    after_by_model = {}
    first_ts = None
    last_ts = None
    invocations = 0
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        ts = parse_ts(rec.get('created_at'))
        if ts is not None:
            if first_ts is None or ts < first_ts:
                first_ts = ts
            if last_ts is None or ts > last_ts:
                last_ts = ts
        if rec.get('type') != 'PLANNER_RESPONSE':
            continue
        invocations += 1
        model = rec.get('model') or 'unknown'
        inp = int(rec.get('input_tokens') or 0)
        cached = int(rec.get('cache_read_tokens') or 0)
        out = int(rec.get('output_tokens') or 0)
        _, rates = match_pricing(model, models_cfg)
        cost = (inp * rates['input'] + cached * rates['cache_read'] + out * rates['output']) / 1_000_000.0 if rates else 0.0

        targets = [by_model]
        if cutoff_dt is not None:
            if ts is not None and ts > cutoff_dt:
                targets.append(after_by_model)
            else:
                targets.append(before_by_model)

        for target in targets:
            bucket = target.setdefault(model, empty_bucket())
            bucket['input_tokens'] += inp
            bucket['cache_read_tokens'] += cached
            bucket['output_tokens'] += out
            bucket['invocations'] += 1
            bucket['cost_usd'] += cost

    duration_sec = round((last_ts - first_ts).total_seconds(), 2) if first_ts and last_ts else 0.0
    result = {
        'conversation_id': conv_id,
        'transcript_path': str(path),
        'invocations': invocations,
        'duration_sec': duration_sec,
        'by_model': {k: {**v, 'cost_usd': round(v['cost_usd'], 6)} for k, v in by_model.items()},
    }
    if cutoff_dt is not None:
        result['before_cutoff'] = {k: {**v, 'cost_usd': round(v['cost_usd'], 6)} for k, v in before_by_model.items()}
        result['after_cutoff'] = {k: {**v, 'cost_usd': round(v['cost_usd'], 6)} for k, v in after_by_model.items()}
    return result


def summarize_group(entries, key='by_model'):
    totals = {'input_tokens': 0, 'cache_read_tokens': 0, 'output_tokens': 0, 'invocations': 0, 'cost_usd': 0.0}
    by_model = {}
    for entry in entries:
        for model, stats in entry[key].items():
            dst = by_model.setdefault(
                model,
                {'input_tokens': 0, 'cache_read_tokens': 0, 'output_tokens': 0, 'invocations': 0, 'cost_usd': 0.0},
            )
            for k in ('input_tokens', 'cache_read_tokens', 'output_tokens', 'invocations'):
                dst[k] += stats[k]
                totals[k] += stats[k]
            dst['cost_usd'] = round(dst['cost_usd'] + stats['cost_usd'], 6)
            totals['cost_usd'] += stats['cost_usd']
    totals['cost_usd'] = round(totals['cost_usd'], 6)
    totals['total_tokens'] = totals['input_tokens'] + totals['cache_read_tokens'] + totals['output_tokens']
    return {'totals': totals, 'by_model': by_model}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--arm', required=True)
    parser.add_argument('--dev-conv', action='append', default=[], help='role=conv_id for dev/reviewer')
    parser.add_argument('--human-conv', action='append', default=[], help='role=conv_id for human simulator')
    parser.add_argument('--cutoff-iso', default='', help='Optional ISO-8601 timestamp splitting build vs phase3 rework')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    cutoff_dt = parse_ts(args.cutoff_iso) if args.cutoff_iso else None
    if args.cutoff_iso and cutoff_dt is None:
        raise ValueError(f'Invalid --cutoff-iso: {args.cutoff_iso}')

    pricing = json.loads(PRICING_PATH.read_text(encoding='utf-8'))
    models_cfg = pricing['models']

    dev_entries = []
    for item in args.dev_conv:
        role, conv_id = item.split('=', 1)
        data = parse_transcript(conv_id, models_cfg, cutoff_dt=cutoff_dt)
        data['role'] = role
        dev_entries.append(data)

    human_entries = []
    for item in args.human_conv:
        role, conv_id = item.split('=', 1)
        data = parse_transcript(conv_id, models_cfg, cutoff_dt=cutoff_dt)
        data['role'] = role
        human_entries.append(data)

    payload = {
        'arm': args.arm,
        'pricing_effective_date': pricing['effective_date'],
        'pricing_note': 'Regular Google Gemini 4 API rates applied (no promo discount).',
        'dev_and_reviewer': {**summarize_group(dev_entries), 'agents': dev_entries},
        'human_simulator': {**summarize_group(human_entries), 'agents': human_entries},
    }
    if cutoff_dt is not None:
        payload['cutoff_iso'] = args.cutoff_iso
        payload['phase_split'] = {
            'build_and_iteration': summarize_group(dev_entries, key='before_cutoff'),
            'phase3_rework': summarize_group(dev_entries, key='after_cutoff'),
        }
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
