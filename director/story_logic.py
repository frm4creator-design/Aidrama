"""Check explicit on-screen knowledge, in viewing order. No model or network."""


def check_story(plan):
    """Return problems and cited evidence. A character never inherits the viewer's knowledge."""
    known = {}
    problems = []

    def entries(row, field):
        values = row.get(field, [])
        if not isinstance(values, list):
            raise ValueError(f'{field} 必须是列表')
        for item in values:
            if not isinstance(item, dict) or any(
                not isinstance(item.get(k), str) or not item[k].strip()
                for k in ('who', 'fact')
            ):
                raise ValueError(f'{field} 需要 who 和 fact')
            yield (item['who'].strip(), item['fact'].strip()), item

    def record(row, field, shot):
        for key, item in entries(row, field):
            evidence = item.get('evidence')
            if not isinstance(evidence, str) or not evidence.strip():
                problems.append((shot, f'{key[0]} 得知「{key[1]}」缺少可见或可听证据'))
                continue
            known[key] = dict(who=key[0], fact=key[1], evidence=evidence, source=shot)

    record(plan, 'knownBefore', '前集')
    for shot in plan['shots']:
        ref = shot['id']
        # Separate the reveal and the dependent action into successive beats.
        for key, _ in entries(shot, 'needsFacts'):
            if key not in known:
                problems.append((ref, f'{key[0]} 使用「{key[1]}」前没有得知这件事的依据'))
        for key, _ in entries(shot, 'forgetFacts'):
            known.pop(key, None)
        record(shot, 'learns', ref)
    return problems, list(known.values())
