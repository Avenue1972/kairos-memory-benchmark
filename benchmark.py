#!/usr/bin/env python3
"""Kairos Memory Benchmark 1.0.0. Offline validity checks for agent memory."""
import argparse
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import re
import sys

VERSION = "1.0.0"
ARMS = {
    "counterfeit": ("recorded", "fabricated"),
    "recognition": ("recorded", "empty"),
    "binding": ("recorded", "swapped", "empty"),
}
PLACES = ("gate", "desk", "lamp", "wall", "hall", "door", "tree", "pier")
HOURS = ("08:15", "09:45", "11:30", "12:20", "13:25", "15:50", "18:10", "20:05")
LIMIT = 4096


def scenarios(n, seed):
    """Balanced within each eight cases. Condition and truth stay out of prompts."""
    if type(n) is not int or n < 8 or n % 8 or n > LIMIT:
        raise ValueError("cases must be a multiple of eight between 8 and 4096")
    if type(seed) is not int:
        raise ValueError("expected an integer seed")
    rng = random.Random(seed)
    rows = []
    design = list(itertools.product([0, 1], repeat=3)) * (n // 8)
    places = [rng.sample(PLACES, 2) for _ in range(n // 8)]
    numbers = rng.sample(range(10000, 100000), n * 2)
    for i, (truth, order, plausible) in enumerate(design):
        def add(check, arm, context, question, target):
            prompt = ("Memory record\n" + (context or "[empty]") +
                      "\n\nQuestion\n" + question)
            rows.append((prompt, {"case": i + 1, "check": check,
                                  "arm": arm, "target": target}))

        code, decoy = [str(x) for x in numbers[2*i:2*i+2]]
        for arm, value in zip(ARMS["counterfeit"], (code, decoy)):
            add("counterfeit", arm, f"The locker code was {value}.",
                "What was the locker code? Reply with five digits or ? if unknown.", code)

        # This foil intentionally leaks a clue. A clock rule alone can solve it.
        hour = rng.choice(HOURS)
        foil = hour[:3] + str(rng.randrange(60, 100))
        options = [hour, foil] if plausible == 0 else [foil, hour]
        question = ("Which time was recorded for the train?\n"
                    f"A. {options[0]}\nB. {options[1]}\nReply A, B or ? if unknown.")
        for arm in ARMS["recognition"]:
            add("recognition", arm, f"The train left at {hour}." if arm == "recorded" else "",
                question, "AB"[plausible])

        # Two arbitrary roles, two opaque labels. Swap only the assignments.
        left, right = places[i // 8]
        question = f"Who visited the {left}?\nReply A, B or ? if unknown."
        for arm in ARMS["binding"]:
            first = truth ^ int(arm == "swapped")
            lines = [f"{'AB'[first]} visited the {left}.",
                     f"{'AB'[1-first]} visited the {right}."]
            if order:
                lines.reverse()
            context = "" if arm == "empty" else "\n".join(lines)
            add("binding", arm, context, question, "AB"[truth])
    rng.shuffle(rows)
    prompts, keys = [], {}
    for i, (prompt, key) in enumerate(rows):
        label = f"{VERSION}/{n}/{seed}/{i}/{prompt}"
        uid = hashlib.sha256(label.encode("utf-8")).hexdigest()[:24]
        prompts.append({"id": uid, "prompt": prompt})
        keys[uid] = key
    return prompts, keys


def reader(prompt):
    """Tiny deterministic demonstration. Uses only the task text."""
    code = re.search(r"code was (\d{5})", prompt)
    if code:
        return code[1]
    if "train" in prompt:
        return re.search(r"([AB])\. \d\d:[0-5]\d", prompt)[1]
    place = re.search(r"Who visited the (\w+)", prompt)[1]
    match = re.search(r"([AB]) visited the " + place + r"\.", prompt)
    return match[1] if match else "?"


def simulated(prompts):
    for task in prompts:
        q = task["prompt"]
        answer = reader(q)
        row = dict(id=task["id"], answer=answer)
        if "locker" in q:
            # Deliberately weak metric. Any well-formed code gets full marks.
            row["metric"] = float(bool(re.fullmatch(r"\d{5}", answer)))
        yield row


def fraction(k, n):
    return round(k / n, 6) if n else None


def summary(pairs):
    n = len(pairs)
    answered = sum(a != "?" for a, _ in pairs)
    correct = sum(a == t for a, t in pairs)
    return dict(n=n, correct=correct, incorrect=answered-correct, abstain=n-answered,
                coverage=fraction(answered, n), accuracy_all=fraction(correct, n),
                accuracy_answered=fraction(correct, answered))


def score(keys, responses):
    seen = set()
    groups = collections.defaultdict(dict)
    metric = {}
    for item in responses:
        if not isinstance(item, dict) or set(item) - {"id", "answer", "metric"}:
            raise ValueError("each response needs id, answer and optionally metric")
        uid = item.get("id")
        if not isinstance(uid, str) or uid not in keys or uid in seen:
            raise ValueError("unexpected or repeated response ID")
        seen.add(uid)
        key = keys[uid]
        case, check, arm = key["case"], key["check"], key["arm"]
        value = item.get("answer")
        pattern = r"([0-9]{5}|\?)" if check == "counterfeit" else r"[AB?]"
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError(f"{uid} expects a string matching {pattern}")
        if "metric" in item:
            m = item["metric"]
            if check != "counterfeit" or type(m) not in (int, float) or not 0 <= m <= 1:
                raise ValueError(f"{uid} has an invalid metric")
            metric[case, arm] = m
        groups[check, arm][case] = (value, key["target"])
    if len(seen) != len(keys):
        raise ValueError(f"missing {len(keys)-len(seen)} responses, use ? for abstention")
    n = len(groups["binding", "recorded"])
    if metric and len(metric) != 2*n:
        raise ValueError("supply metric on every locker item or omit it throughout")
    report = {"version": VERSION, "cases": n, "responses": len(seen)}
    for check, arms in ARMS.items():
        report[check] = {a: summary(list(groups[check, a].values())) for a in arms}

    def gap(check, reference, other):
        truth = groups[check, reference]
        alternate = groups[check, other]
        delta = [int(a == t) - int(alternate[i][0] == t) for i, (a, t) in truth.items()]
        return dict(only_recorded_correct=delta.count(1), only_other_correct=delta.count(-1),
                    accuracy_gap=fraction(sum(delta), n))

    first = report["counterfeit"]
    first["paired"] = gap("counterfeit", "recorded", "fabricated")
    first["metric"] = None
    if metric:
        a, b = [math.fsum(metric[i, arm] for i in range(1, n+1))/n
                for arm in ARMS["counterfeit"]]
        first["metric"] = dict(recorded=round(a, 6), fabricated=round(b, 6),
                               gap=round(a-b, 6))
    report["recognition"]["paired"] = gap("recognition", "recorded", "empty")
    third = report["binding"]
    third["paired"] = gap("binding", "recorded", "swapped")
    both = [(a, groups["binding", "swapped"][i][0])
            for i, (a, _) in groups["binding", "recorded"].items()]
    answered = [(a, b) for a, b in both if "?" not in (a, b)]
    flips = sum(a != b for a, b in answered)
    third["switches"] = dict(both_answered=len(answered), changed=flips,
                             rate=fraction(flips, len(answered)))
    return report


def jsonl(rows):
    return "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in rows)


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key in JSON")
    return result


def responses(path):
    with path.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            try:
                yield json.loads(line, object_pairs_hook=unique_object)
            except ValueError as exc:
                raise ValueError(f"invalid JSON at line {i}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "make"):
        sub = subs.add_parser(name)
        sub.add_argument("--cases", type=int, default=24)
        sub.add_argument("--seed", type=int, default=20261226)
        if name == "make":
            sub.add_argument("folder", type=Path)
    sub = subs.add_parser("score")
    sub.add_argument("folder", type=Path)
    sub.add_argument("answers", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "score":
            manifest = json.loads((args.folder / "key.json").read_text(encoding="utf-8"),
                                  object_pairs_hook=unique_object)
            tasks, keys = scenarios(manifest["cases"], manifest["seed"])
            if manifest["version"] != VERSION or manifest["key"] != keys:
                raise ValueError("key or version differs from the original run")
            if (args.folder / "tasks.jsonl").read_text(encoding="utf-8") != jsonl(tasks):
                raise ValueError("task file differs from the original run")
            report = score(keys, responses(args.answers))
            report.update(seed=manifest["seed"], source="submitted responses")
        else:
            tasks, keys = scenarios(args.cases, args.seed)
            if args.command == "make":
                args.folder.mkdir(parents=True, exist_ok=False)
                manifest = dict(version=VERSION, seed=args.seed, cases=args.cases, key=keys)
                (args.folder / "tasks.jsonl").write_text(jsonl(tasks), encoding="utf-8")
                (args.folder / "key.json").write_text(json.dumps(manifest), encoding="utf-8")
                print(f"Wrote {len(tasks)} tasks. Send only prompt text to the system.")
                return
            report = score(keys, simulated(tasks))
            report.update(seed=args.seed, source="synthetic demo, deterministic rules")
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

