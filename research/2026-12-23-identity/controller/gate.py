#!/usr/bin/env python3
"""G47 mechanism gate: reject a candidate that only retunes constants or renames things.

This is a structural AST check, not a scientific-quality judge. A pass only
means the executable mechanism changed beyond literal constants / identifier
names; visual/adjudication gates decide whether the idea worked.
"""
import argparse, ast, difflib, hashlib, json
from collections import Counter
from pathlib import Path

class Normalize(ast.NodeTransformer):
    """Erase literal values and identifier spellings; keep operators, calls,
    attribute names, control flow and statement/expression structure."""
    def visit_Constant(self, node):
        return ast.copy_location(ast.Constant(value=f"<{type(node.value).__name__}>"), node)
    def visit_Name(self, node):
        return ast.copy_location(ast.Name(id="<name>", ctx=node.ctx), node)
    def visit_arg(self, node):
        return ast.copy_location(ast.arg(arg="<arg>", annotation=node.annotation), node)

def strip_docstrings(tree):
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str):
                n.body = n.body[1:] or [ast.Pass()]
    return tree

def analyze(path):
    src = Path(path).read_text()
    raw = ast.parse(src)
    funcs = [n.name for n in ast.walk(raw) if isinstance(n, ast.FunctionDef)]
    consts = {}
    for n in raw.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                consts[n.targets[0].id] = ast.literal_eval(n.value)
            except Exception:
                pass
    tree = strip_docstrings(ast.parse(src))
    norm = Normalize().visit(tree)
    ast.fix_missing_locations(norm)
    dumped = ast.dump(norm, include_attributes=False)
    return {"src": src, "norm_dump": dumped, "funcs": funcs, "consts": consts,
            "sha256": hashlib.sha256(src.encode()).hexdigest(), "tree": tree}

def classify(parent, candidate):
    p, c = analyze(parent), analyze(candidate)
    same = p["norm_dump"] == c["norm_dump"]
    funcs_added = sorted(set(c["funcs"]) - set(p["funcs"]))
    funcs_removed = sorted(set(p["funcs"]) - set(c["funcs"]))
    changed_consts = sorted(k for k in set(p["consts"]) & set(c["consts"]) if p["consts"][k] != c["consts"][k])
    if same:
        verdict, reason = "REJECT_TUNING_ONLY", "normalized AST identical: only literals and/or identifier names differ; not a new computational mechanism"
    else:
        verdict = "PASS_MECHANISM_DIFF"
        reason = "normalized executable AST changed beyond constants/identifiers"
    return {"gate": "g47-mechanism-v1", "verdict": verdict, "reason": reason,
            "parent": str(parent), "candidate": str(candidate),
            "parent_sha256": p["sha256"], "candidate_sha256": c["sha256"],
            "same_normalized_ast": same, "functions_added": funcs_added,
            "functions_removed": funcs_removed, "changed_constants": changed_consts}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent", required=True); ap.add_argument("--candidate", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    r = classify(a.parent, a.candidate)
    txt = json.dumps(r, indent=2, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(txt + "\n")
    print(txt)
    raise SystemExit(0 if r["verdict"] == "PASS_MECHANISM_DIFF" else 2)
