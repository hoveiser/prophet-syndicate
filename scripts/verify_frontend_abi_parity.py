#!/usr/bin/env python3
"""Verify 100% ABI parity between contracts/prophet_syndicate.py and frontend/src/."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "prophet_syndicate.py"
FRONTEND_SRC = ROOT / "frontend" / "src"

BANNED_TEMPLATES = (
    "Security Guard Lab",
    "What-If Simulator",
    "Consensus & Prompt Inspector",
)


def extract_contract_methods(src: str) -> dict[str, dict]:
    tree = ast.parse(src)
    methods = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "ProphetSyndicate":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and not item.name.startswith("_"):
                    decs = [ast.unparse(d) for d in item.decorator_list]
                    if any("gl.public" in d for d in decs):
                        params = [a.arg for a in item.args.args if a.arg != "self"]
                        defaults = len(item.args.defaults)
                        methods[item.name] = {
                            "min_args": len(params) - defaults,
                            "max_args": len(params),
                            "params": params,
                            "readonly": any("view" in d for d in decs),
                        }
    return methods


def main() -> int:
    methods = extract_contract_methods(CONTRACT.read_text(encoding="utf-8"))
    errors = []

    read_pat = re.compile(r'readJson(?:<[^>]+>)?\([^,]+,\s*"([a-zA-Z0-9_]+)"(?:,\s*\[([^\]]*)\])?')
    act_pat = re.compile(r'onAct\([^,]+,\s*"([a-zA-Z0-9_]+)"(?:,\s*\[([^\]]*)\])?')
    hand_abi_pat = re.compile(r'\babi\s*:\s*\[')

    found_calls = []
    for tsx in FRONTEND_SRC.rglob("*.ts*"):
        text = tsx.read_text(encoding="utf-8")
        for banned in BANNED_TEMPLATES:
            if banned.lower() in text.lower():
                errors.append(f"{tsx.relative_to(ROOT)}: contains banned templated string '{banned}'")
        if hand_abi_pat.search(text):
            errors.append(f"{tsx.relative_to(ROOT)}: contains prohibited hand-typed abi override")

        for pat, kind in ((read_pat, "view"), (act_pat, "write")):
            for m in pat.finditer(text):
                fn = m.group(1)
                arg_str = (m.group(2) or "").strip()
                arg_count = 0 if not arg_str else len([x for x in arg_str.split(",") if x.strip()])
                found_calls.append((tsx.relative_to(ROOT), fn, kind, arg_count))
                if fn not in methods:
                    errors.append(f"{tsx.relative_to(ROOT)}: calls unknown contract method '{fn}'")
                    continue
                spec = methods[fn]
                if kind == "view" and not spec["readonly"]:
                    errors.append(f"{tsx.relative_to(ROOT)}: readJson called on non-view '{fn}'")
                if kind == "write" and spec["readonly"]:
                    errors.append(f"{tsx.relative_to(ROOT)}: onAct called on view '{fn}'")
                if not (spec["min_args"] <= arg_count <= spec["max_args"]):
                    errors.append(
                        f"{tsx.relative_to(ROOT)}: '{fn}' arity {arg_count} outside [{spec['min_args']}, {spec['max_args']}]"
                    )

    print(f"Contract public methods discovered: {len(methods)}")
    print(f"Frontend contract calls verified: {len(found_calls)}")
    for file_rel, fn, kind, argc in found_calls:
        print(f"  OK  {file_rel}: {fn}({argc} args) [{kind}]")
    if errors:
        print("\nABI PARITY ERRORS:")
        for e in errors:
            print("  FAIL:", e)
        return 1
    print("ABI parity passed: 0 mismatches!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
