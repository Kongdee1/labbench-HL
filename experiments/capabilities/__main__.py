"""Inspect or replay one simulated C1 action using a public observation JSON file."""

import argparse
import json
from pathlib import Path
import sys
from .v1.cases import samples
from .v1.judges import AUDIT
from .v1.run import checked
from .v1.study import CANDIDATES, MODES, WARMUP, catalog, channel


def decode(raw):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("duplicate field")
        return data

    def reject(value):
        raise ValueError("nonfinite " + value)

    data = json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    if not isinstance(data, dict):
        raise ValueError("expected an observation object")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", nargs="?", help="e.g. NAV05. Omit to list all operations."
    )
    parser.add_argument("--seed", type=int)
    parser.add_argument("--mode", choices=MODES)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--input", type=Path, help="Use a local JSON observation. A dash reads stdin."
    )
    group.add_argument(
        "--template",
        action="store_true",
        help="Print the requested fixture as editable JSON.",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="Run a post-job judge on separate evidence.",
    )
    args = parser.parse_args()
    name = checked()
    actions = catalog()
    if not args.action:
        for key, action in actions.items():
            print(key, action, "[audit]" if key in AUDIT else "")
        return 0
    code = args.action.upper()
    if code not in actions:
        parser.error("unknown action")
    if args.input and (args.seed is not None or args.mode):
        parser.error("select either fixture or file input")
    if args.input:
        try:
            obs = decode(
                sys.stdin.read()
                if str(args.input) == "-"
                else args.input.read_text(encoding="utf-8-sig")
            )
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    else:
        obs = samples(WARMUP if args.seed is None else args.seed)[code].input(
            args.mode or "normal"
        )
    if args.template:
        print(json.dumps(obs, ensure_ascii=False, indent=2))
        return 0
    if args.audit != (code in AUDIT):
        parser.error("use --audit only for VOL07 and MIX06")
    try:
        with channel(CANDIDATES[name]) as step:
            out = step(code, obs)
    except (ValueError, ArithmeticError) as exc:
        parser.error(str(exc))
    print(
        json.dumps(
            dict(
                action=code,
                scope="audit" if args.audit else "simulation",
                version=name,
                result=out,
            ),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )
    return 2 if "error" in out else 1 if "stop" in out else 0


if __name__ == "__main__":
    sys.exit(main())
