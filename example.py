"""Offline example adapter. Replace answer() with your own isolated call."""
import json
from pathlib import Path
import sys
from benchmark import reader


def answer(prompt):
    # Forward just this prompt to a fresh session. Return a string.
    return reader(prompt)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 example.py run/tasks.jsonl answers.jsonl")
    with Path(sys.argv[1]).open(encoding="utf-8") as tasks, \
            Path(sys.argv[2]).open("x", encoding="utf-8") as out:
        for line in tasks:
            task = json.loads(line)
            result = {"id": task["id"], "answer": answer(task["prompt"])}
            out.write(json.dumps(result, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

