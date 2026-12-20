#!/usr/bin/env python3
"""Verify 100% ABI parity AND view-response key parity between contracts/prophet_syndicate.py and frontend/src/."""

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


def extract_view_keys(src: str) -> dict[str, set[str]]:
    """Extract exact returned dict keys for summary, holder, epoch, position, and telemetry."""
    e_m = re.search(r'E_FIELDS\s*=\s*tuple\("([^"]+)"\.split\(\)\)', src)
    p_m = re.search(r'P_FIELDS\s*=\s*tuple\("([^"]+)"\.split\(\)\)', src)
    epoch_keys = set(e_m.group(1).split()) if e_m else set()
    epoch_keys |= {"phase", "grid_position"}
    pos_keys = set(p_m.group(1).split()) if p_m else set()

    tree = ast.parse(src)
    summary_keys: set[str] = set()
    holder_keys: set[str] = set()
    telemetry_keys: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "get_custody_accounting_summary":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "dumps":
                    if sub.args and isinstance(sub.args[0], ast.Dict):
                        for k, v in zip(sub.args[0].keys, sub.args[0].values):
                            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                                summary_keys.add(k.value)
                                if k.value == "telemetry" and isinstance(v, ast.Dict):
                                    for tk in v.keys:
                                        if isinstance(tk, ast.Constant) and isinstance(tk.value, str):
                                            telemetry_keys.add(tk.value)
        if isinstance(node, ast.FunctionDef) and node.name == "get_holder_accounting":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "dumps":
                    if sub.args and isinstance(sub.args[0], ast.Dict):
                        for k in sub.args[0].keys:
                            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                                holder_keys.add(k.value)
    return {
        "summary": summary_keys,
        "holder": holder_keys,
        "epoch": epoch_keys,
        "position": pos_keys,
        "telemetry": telemetry_keys,
    }


def main() -> int:
    src = CONTRACT.read_text(encoding="utf-8")
    methods = extract_contract_methods(src)
    view_keys = extract_view_keys(src)
    errors = []

    read_pat = re.compile(r'readJson(?:<[^>]+>)?\([^,]+,\s*"([a-zA-Z0-9_]+)"(?:,\s*\[([^\]]*)\])?')
    act_pat = re.compile(r'onAct\([^,]+,\s*"([a-zA-Z0-9_]+)"(?:,\s*\[([^\]]*)\])?')
    hand_abi_pat = re.compile(r'\babi\s*:\s*\[')

    key_patterns = {
        "summary": re.compile(r'\bsummary\?\.([a-zA-Z_][a-zA-Z0-9_]*)'),
        "holder": re.compile(r'\bholder\?\.([a-zA-Z_][a-zA-Z0-9_]*)'),
        "epoch": re.compile(r'\b(?:activeEpoch\?\.|row\.)([a-zA-Z_][a-zA-Z0-9_]*)'),
        "position": re.compile(r'\bpos\?\.([a-zA-Z_][a-zA-Z0-9_]*)'),
        "telemetry": re.compile(r'\btelemetry\?\.([a-zA-Z_][a-zA-Z0-9_]*)'),
    }

    found_calls = []
    verified_keys = 0
    for tsx in FRONTEND_SRC.rglob("*.ts*"):
        text = tsx.read_text(encoding="utf-8")
        for banned in BANNED_TEMPLATES:
            if banned.lower() in text.lower():
                errors.append(f"{tsx.relative_to(ROOT)}: contains banned templated string '{banned}'")
        if hand_abi_pat.search(text):
            errors.append(f"{tsx.relative_to(ROOT)}: contains prohibited hand-typed abi override")

        # Check raw BigInt() on form inputs in UI components
        if "ui" in tsx.parts and re.search(r'\bBigInt\((?:seniorStake|juniorStake|seniorGen|juniorGen|pgtAmount)', text):
            errors.append(f"{tsx.relative_to(ROOT)}: unguarded BigInt() on raw UI input state")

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

        for bucket, kpat in key_patterns.items():
            allowed = view_keys[bucket]
            for km in kpat.finditer(text):
                key = km.group(1)
                verified_keys += 1
                if key not in allowed:
                    errors.append(f"{tsx.relative_to(ROOT)}: accesses unknown {bucket} key '{key}'")

    print(f"Contract public methods discovered: {len(methods)}")
    print(f"Frontend contract calls verified: {len(found_calls)}")
    print(f"View-response key accesses verified: {verified_keys}")
    for bucket, ks in view_keys.items():
        print(f"  {bucket}: {len(ks)} contract keys")
    if errors:
        print("\nPARITY ERRORS:")
        for e in errors:
            print("  FAIL:", e)
        return 1
    print("ABI + view-key + BigInt-guard parity passed: 0 mismatches!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
