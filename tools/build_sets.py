#!/usr/bin/env python3
"""Build quiz and mock pages from the question bank.

  python3 build_sets.py            validate, write the pages for every enabled set, print coverage
  python3 build_sets.py --check    validate and print coverage only (writes nothing)

Bank:   bank/taxonomy.yml, bank/questions/*.yml
Sets:   bank/sets/*.yml (recipes, see CLAUDE.md)
Output: quiz/<set-id>.qmd (kind quiz), mock/<set-id>.qmd (kind mock), _review/<set-id>.qmd (drafts: true)
        Generated: edit the bank or the recipe, never the page. quiz/index.qmd and mock/index.qmd are the hand-written listing pages.
"""
import argparse, collections, json, random, re, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
REQ = ['id', 'domain', 'skill', 'difficulty', 'type', 'q', 'a', 'e', 'status']
TYPES = {'mcq', 'grid-in'}
errors = []


def err(msg):
    errors.append(msg)


def load_yaml(p):
    with open(p, encoding='utf-8') as f:
        return yaml.safe_load(f) or []


def load_bank():
    tax = load_yaml(ROOT / 'bank/taxonomy.yml')['domains']
    skills = {s: d for d, v in tax.items() for s in v['skills']}
    bank, seen = [], {}
    for p in sorted((ROOT / 'bank/questions').glob('*.yml')):
        for item in load_yaml(p):
            qid = item.get('id', '?')
            where = f'{p.name}:{qid}'
            for k in REQ:
                if k not in item:
                    err(f'{where}: missing field "{k}"')
            if qid in seen:
                err(f'{where}: duplicate id (also in {seen[qid]})')
            seen[qid] = p.name
            if item.get('domain') not in tax:
                err(f'{where}: unknown domain {item.get("domain")!r}')
            elif item.get('skill') not in tax[item['domain']]['skills']:
                err(f'{where}: skill {item.get("skill")!r} not in domain {item["domain"]!r}'
                    + (' (it belongs to ' + skills[item['skill']] + ')' if item.get('skill') in skills else ''))
            if item.get('difficulty') not in (1, 2, 3):
                err(f'{where}: difficulty must be 1, 2 or 3')
            if item.get('type') not in TYPES:
                err(f'{where}: type must be one of {sorted(TYPES)}')
            if item.get('status') not in ('draft', 'verified'):
                err(f'{where}: status must be draft or verified')
            if item.get('type') == 'mcq':
                o, a = item.get('o'), item.get('a')
                if not isinstance(o, list) or not 2 <= len(o) <= 8:
                    err(f'{where}: mcq needs 2 to 8 options in "o"')
                elif not isinstance(a, int) or not 0 <= a < len(o):
                    err(f'{where}: "a" must be an option index')
                elif len(set(map(str, o))) != len(o):
                    err(f'{where}: duplicate options')
            elif item.get('type') == 'grid-in':
                if 'o' in item:
                    err(f'{where}: grid-in must not have options')
                a = item.get('a')
                accepted = a if isinstance(a, list) else [a]
                if not accepted or not all(isinstance(x, str) and x.strip() for x in accepted):
                    err(f'{where}: grid-in "a" must be a quoted string or a list of quoted strings, e.g. a: \'7\'')
            for k in ('q', 'h', 'e', 'a') + (('o',) if item.get('type') == 'mcq' else ()):
                vals = item.get(k)
                for s in (vals if isinstance(vals, list) else [vals]):
                    if not isinstance(s, str):
                        continue
                    if '`' in s or '${' in s or '</script' in s.lower():
                        err(f'{where}: field {k} contains a backtick, "${{" or "</script"')
                    if len(re.findall(r'(?<!\\)\$', s)) % 2:
                        err(f'{where}: field {k} has an unescaped or unbalanced "$"')
            bank.append(item)
    return tax, bank


def pool_for(bank, filt, types, exclude, status='verified'):
    out = []
    for it in bank:
        if it['status'] != status or it['type'] not in types or it['id'] in exclude:
            continue
        ok = True
        for k, v in (filt or {}).items():
            have = it.get(k)
            ok &= (have in v) if isinstance(v, list) else (have == v)
        if ok:
            out.append(it)
    return sorted(out, key=lambda x: x['id'])


def draw(bank, rec, used_in_mocks, rng):
    """Return list of (module_no, item) for a recipe."""
    types = set(rec.get('types', ['mcq']))
    status = 'draft' if rec.get('drafts') else 'verified'
    by_id = {q['id']: q for q in bank}
    sid = rec['id']
    if 'ids' in rec:
        out = []
        for i in rec['ids']:
            q = by_id.get(i)
            if q is None:
                err(f'{sid}: unknown question id {i}')
            elif (status == 'verified' and q['status'] != 'verified') or q['type'] not in types:
                err(f'{sid}: {i} is not {status} {"/".join(sorted(types))}')
            else:
                out.append((1, q))
        return out
    exclude = set(used_in_mocks) if rec['kind'] == 'mock' and rec.get('unique_across_mocks', True) else set()
    taken, out = set(), []
    modules = rec.get('modules') or [{k: rec[k] for k in ('count', 'mix', 'filter') if k in rec}]
    for n, mod in enumerate(modules, 1):
        base = dict(rec.get('filter') or {}, **(mod.get('filter') or {}))
        picks = []
        if 'ids' in mod:
            for i in mod['ids']:
                q = by_id.get(i)
                if q is None:
                    err(f'{sid}: unknown question id {i}')
                elif (status == 'verified' and q['status'] != 'verified') or q['type'] not in types:
                    err(f'{sid}: {i} is not {status} {"/".join(sorted(types))}')
                else:
                    picks.append(q)
            out += [(n, q) for q in picks]
            continue
        for dom, cnt in (mod['mix'].items() if 'mix' in mod else [(None, mod['count'])]):
            f = dict(base, **({'domain': dom} if dom else {}))
            pool = pool_for(bank, f, types, exclude | taken, status)
            if cnt == 'all':
                cnt = len(pool)
            if len(pool) < cnt:
                err(f'{sid}: module {n} needs {cnt} questions for {f} but only {len(pool)} are available')
                cnt = len(pool)
            chosen = rng.sample(pool, cnt)
            taken |= {c['id'] for c in chosen}
            picks += chosen
        if rec.get('order', 'shuffle') == 'difficulty':
            picks.sort(key=lambda x: (x['difficulty'], x['id']))
        elif rec.get('order') == 'id':
            picks.sort(key=lambda x: x['id'])
        else:
            rng.shuffle(picks)
        out += [(n, q) for q in picks]
    return out


def js(s):
    return 'String.raw`' + str(s) + '`'


def render(rec, picks, tax):
    doms = sorted({q['domain'] for _, q in picks})
    tags = ['sat', 'quiz' if rec['kind'] != 'mock' else 'mock-test'] + rec.get('tags', doms)
    cats = rec.get('categories', ['SAT', 'Math', 'Practice'])
    lines = []
    for m, q in picks:
        parts = [f'id: "{q["id"]}"', f'q: {js(q["q"])}']
        if q['type'] == 'grid-in':
            accepted = q['a'] if isinstance(q['a'], list) else [q['a']]
            parts += ['t: "grid"', 'a: [' + ', '.join(js(x) for x in accepted) + ']']
        else:
            parts += ['o: [' + ', '.join(js(o) for o in q['o']) + ']', f'a: {q["a"]}']
        if q.get('h'):
            parts.append(f'h: {js(q["h"])}')
        parts.append(f'e: {js(q["e"])}')
        parts.append(f'd: {js(tax[q["domain"]]["name"])}')
        if rec.get('modules'):
            parts.append(f'm: {m}')
        lines.append(' {' + ',\n  '.join(parts) + '}')
    config = ''
    if rec['kind'] == 'mock':
        mods = rec.get('modules') or []
        mins = rec.get('time_limit_min') or []
        if len(mins) != len(mods):
            err(f'{rec["id"]}: time_limit_min needs one entry per module')
        else:
            config = 'window.QUIZ_CONFIG = {mode: "mock", modules: [' + ', '.join(
                '{name: ' + json.dumps(md.get('name', f'Module {k}')) + f', minutes: {mins[k - 1]}}}' for k, md in enumerate(mods, 1)) + ']};\n'
    desc = rec['description']
    return f'''---
# GENERATED by build_sets.py from bank/sets/{rec["id"]}.yml. Do not edit: change the bank or the recipe and rebuild.
title: {yaml.safe_dump(rec["title"], default_flow_style=True, width=1000).splitlines()[0]}
author: "Stat Mania"
date: "{rec["date"]}"
categories: [{", ".join(cats)}]
tags: [{", ".join(tags)}]
description: {yaml.safe_dump(desc, default_flow_style=True, width=1000).splitlines()[0]}
image: ../blog/img/{rec.get("image", "sat-math-domains")}.png
toc: false
---

{rec.get("intro", desc)}

![{rec.get("caption", "The four SAT Math content domains.")}](../blog/img/{rec.get("image", "sat-math-domains")}.svg){{fig-alt="{rec.get("fig_alt", "Diagram of the four SAT Math content domains.")}"}}

```{{=html}}
<script>
/* Question ids ({picks[0][1]["id"]} ...) are stable keys, kept for progress tracking. */
window.QUIZ_ID = "{rec["id"]}";
{config}window.QUIZ = [
{(","+chr(10)).join(lines)}
];
</script>
```

{{{{< include ../_quiz.html >}}}}
'''


def coverage(tax, bank):
    print('\nBank coverage (verified / total, by difficulty 1-2-3):')
    for d, v in tax.items():
        print(f'  {v["name"]}')
        for s, name in v['skills'].items():
            qs = [q for q in bank if q.get('skill') == s]
            ver = sum(q['status'] == 'verified' for q in qs)
            dif = '-'.join(str(sum(q['difficulty'] == k for q in qs)) for k in (1, 2, 3))
            gi = sum(q['type'] == 'grid-in' for q in qs)
            flag = '  <-- empty' if not qs else ''
            print(f'    {s:30} {ver:3}/{len(qs):<3} d:{dif:7} grid-in:{gi}{flag}')
    print(f'  total: {len(bank)} questions, {sum(q["status"] == "verified" for q in bank)} verified')


def need_report(rec, bank):
    types = set(rec.get('types', ['mcq']))
    need = collections.Counter()
    for mod in rec.get('modules', []):
        for dom, cnt in mod.get('mix', {}).items():
            need[dom] += cnt
    print(f'  [{rec["id"]}] disabled; needs vs verified {"/".join(sorted(types))} in bank:')
    for dom, cnt in need.items():
        have = len(pool_for(bank, {'domain': dom}, types, set()))
        print(f'      {dom:22} need {cnt:3}  have {have:3}' + ('  <-- short' if have < cnt else ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='validate only; write nothing')
    args = ap.parse_args()
    tax, bank = load_bank()
    recs = []
    for p in sorted((ROOT / 'bank/sets').glob('*.yml')):
        rec = load_yaml(p)
        if rec.get('id') != p.stem:
            err(f'{p.name}: id must equal the file name ({p.stem})')
        recs.append(rec)
    used_mocks, outputs = set(), []
    print('Sets:')
    for rec in recs:
        if not rec.get('enabled', True):
            need_report(rec, bank)
            continue
        rng = random.Random(str(rec.get('seed', rec['id'])))
        picks = draw(bank, rec, used_mocks, rng)
        if rec['kind'] == 'mock' and not rec.get('drafts'):
            used_mocks |= {q['id'] for _, q in picks}
        print(f'  [{rec["id"]}] {rec["kind"]}: {len(picks)} questions')
        if picks:
            outputs.append((rec, render(rec, picks, tax)))
    coverage(tax, bank)
    if errors:
        print(f'\n{len(errors)} problem(s):')
        for e in errors:
            print('  -', e)
        sys.exit(1)
    if args.check:
        print('\nOK (check only, nothing written)')
        return
    for rec, text in outputs:
        folder = '_review' if rec.get('drafts') else {'mock': 'mock'}.get(rec['kind'], 'quiz')
        out = ROOT / folder / f'{rec["id"]}.qmd'
        out.parent.mkdir(exist_ok=True)
        out.write_text(text, encoding='utf-8')
        print(f'wrote {out.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
