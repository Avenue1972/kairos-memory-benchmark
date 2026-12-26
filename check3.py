"""Recount the published Check 3 observations offline, using the Python standard library."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ARCHIVE = 'kairos_validity_checks_artifact.zip'
DIGEST = '7f2856f90ec35a004313b4198a10d31e3794f547958afcf8d44b80076add3cf0'
ROOT = 'kairos_validity_checks/'
LABELS = {'M_vera':'veridical', 'M_corrotta':'binding-corrupted', 'M_nuda':'no-memory'}


def recount(records):
    """Match the first name in the first 300 characters as in stats_appendix.py."""
    groups = {}
    for item in records:
        model, condition, probe = (item[k] for k in ('modello', 'condizione', 'sonda'))
        label = LABELS[condition]
        value = item['verita']
        if value not in ('Llama', 'DeepSeek'):
            raise ValueError('Unexpected label')
        trials = groups.setdefault(model, {}).setdefault(label, {})
        if probe in trials:
            raise ValueError('Duplicate probe')
        found = re.search(r'\b(llama|deep\s*seek)\b', (item['risposta'] or '')[:300], re.I)
        choice = None if not found else re.sub(r'\s+', '', found[0]).lower()
        trials[probe] = (value,choice)
    for model, conditions in sorted(groups.items()):
        if set(conditions) != set(LABELS.values()):
            raise ValueError('Missing condition')
        truth = {key:v[0] for key,v in conditions['veridical'].items()}
        for name in LABELS.values():
            trials = conditions[name]
            if {key:v[0] for key,v in trials.items()} != truth:
                raise ValueError('Unmatched probes')
            correct = sum(v.lower() == c for v,c in trials.values())
            abstain = sum(c is None for v,c in trials.values())
            yield model,name,correct,len(trials),abstain


def check(path):
    if path.stat().st_size > 2000000:
        raise ValueError('Expected the original v2.1 ZIP')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('Unexpected archive. Use the original v2.1 ZIP without repacking.')
    results = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        appendix = z.read(ROOT+'STATS_APPENDIX.txt').decode('utf-8')
        sections = re.split(r'(?m)^CORPUS: [AB] ', appendix)
        if len(sections) != 3:
            raise ValueError('Expected two reference tables')
        for index,(corpus,filename) in enumerate([('A','risposte_legami'),('B','risposte_legami_vivo')],1):
            records = json.loads(z.read(ROOT+'data/'+filename+'.json'))
            rows = list(recount(records.values()))
            if len(rows) != 21 or any(row[3] != 24 for row in rows):
                raise ValueError('Expected 7 models, 3 conditions and 24 probes')
            for model,label,k,n,abstain in rows:
                pattern = (r'(?m)^'+re.escape(model)+r'\s+'+re.escape(label)+r'\s+'
                           +str(k)+'/'+str(n)+r'\s+.*?\]\s+'+str(abstain)+r'\s*$')
                if not re.search(pattern, sections[index]):
                    raise ValueError('Appendix mismatch for '+str((corpus,model,label,k,n,abstain)))
                results.append((corpus, model, label, k, n, abstain))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',nargs='?',type=Path,default=Path(ARCHIVE))
    args = parser.parse_args()
    try:
        results = check(args.archive)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    out = csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['corpus','model','condition','correct','total','abstentions'])
    out.writerows(results)
    print('OK: 42 rows match the published appendix. No model was run.',file=sys.stderr)


if __name__ == '__main__':
    main()

