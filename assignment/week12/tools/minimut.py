"""Μικρό εργαλείο mutation testing: μεταλλαγμένα από το AST, ένα τη φορά, απέναντι στα tests σας.

Χρήση (από τον φάκελο studyroom/, με ενεργό το venv):

    python ../assignment/week12/tools/minimut.py src/studyroom/rules.py -- python -m pytest -x -q -p no:randomly
    python minimut.py src/studyroom/penalties.py --list -- python -m pytest -x -q    # μόνο η λίστα
    python minimut.py src/studyroom/rules.py --only 7,12 -- python -m pytest -x -q    # ξανά μόνο τα M07, M12
    python minimut.py src/studyroom/rules.py --json results/mut_rules.json -- python -m pytest -x -q

Ό,τι ακολουθεί το "--" είναι η εντολή των tests· τρέχει μία φορά χωρίς αλλαγή
(πρέπει να περνά) και μετά μία φορά για κάθε μεταλλαγμένο. Ένα μεταλλαγμένο
**σκοτώνεται** όταν η εντολή αποτύχει ή ξεπεράσει το --timeout. Αλλιώς **επιζεί**.

Τελεστές μετάλλαξης:
    σύγκριση   <  ↔ <=,  > ↔ >=,  == ↔ !=,  in ↔ not in,  is ↔ is not
    αριθμητική +  ↔ -,   * ↔ /,   // ↔ /,   % → *
    λογική     and ↔ or,  not x → x,  True ↔ False
    σταθερά    ακέραιος n → n + 1
    επιστροφή  return x → return None   (μόνο με --return-none)

Μια γραμμή με το σχόλιο `# pragma: no mutate` εξαιρείται. Docstrings, type hints
και ο κώδικας κάτω από `if __name__ == "__main__":` εξαιρούνται πάντα.

Το αρχείο-στόχος επανέρχεται στο αρχικό του περιεχόμενο στο τέλος, και σε
Ctrl+C. Αν το πρόγραμμα σκοτωθεί απότομα, το αρχικό σώζεται στο <αρχείο>.orig.

Μόνο βιβλιοθήκη της Python· τρέχει σε Windows, macOS και Linux. Για μεγαλύτερη
δουλειά υπάρχουν τα mutmut (Linux, macOS, WSL) και cosmic-ray.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
            ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
            ast.Is: ast.IsNot, ast.IsNot: ast.Is}
BIN_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult,
            ast.FloorDiv: ast.Div, ast.Mod: ast.Mult}
SYM = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
       ast.In: "in", ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not",
       ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%",
       ast.And: "and", ast.Or: "or"}


@dataclass
class Mutant:
    id: int
    line: int
    kind: str
    desc: str
    source: str
    status: str = "—"
    seconds: float = 0.0


def _skip_ranges(tree: ast.Module) -> list[tuple[int, int]]:
    """Γραμμές που δεν μεταλλάσσονται: docstrings, type hints, if __name__ == '__main__'."""
    ranges = []
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                and isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str):
            ranges.append((body[0].lineno, body[0].end_lineno or body[0].lineno))
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name) \
                and node.test.left.id == "__name__":
            ranges.append((node.lineno, node.end_lineno or node.lineno))
    return ranges


def _annotation_nodes(tree: ast.Module) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        anns = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            anns.append(node.returns)
            for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
                anns.append(a.annotation)
            for a in (node.args.vararg, node.args.kwarg):
                if a is not None:
                    anns.append(a.annotation)
        elif isinstance(node, ast.AnnAssign):
            anns.append(node.annotation)
        for ann in anns:
            if ann is not None:
                ids.update(id(n) for n in ast.walk(ann))
    return ids


def generate(path: Path, return_none: bool = False) -> list[Mutant]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    skip = _skip_ranges(tree)
    ann = _annotation_nodes(tree)

    def allowed(node: ast.AST) -> bool:
        ln = getattr(node, "lineno", None)
        if ln is None or id(node) in ann:
            return False
        if any(a <= ln <= b for a, b in skip):
            return False
        return "pragma: no mutate" not in lines[ln - 1]

    # Κάθε υποψήφια μετάλλαξη: (διαδρομή στο AST, συνάρτηση που αλλάζει το αντίγραφο, περιγραφή)
    sites: list[tuple[int, str, str, callable]] = []
    nodes = list(ast.walk(tree))
    index = {id(n): i for i, n in enumerate(nodes)}

    for node in nodes:
        if not allowed(node):
            continue
        i = index[id(node)]
        if isinstance(node, ast.Compare):
            for j, op in enumerate(node.ops):
                new = CMP_SWAP.get(type(op))
                if new:
                    def f(n, j=j, new=new):
                        n.ops[j] = new()
                    sites.append((node.lineno, "σύγκριση", f"{SYM[type(op)]} → {SYM[new]}", (i, f)))
        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            new = BIN_SWAP.get(type(node.op))
            if new:
                def f(n, new=new):
                    n.op = new()
                sites.append((node.lineno, "αριθμητική", f"{SYM[type(node.op)]} → {SYM[new]}", (i, f)))
        elif isinstance(node, ast.BoolOp):
            new = ast.Or if isinstance(node.op, ast.And) else ast.And
            def f(n, new=new):
                n.op = new()
            sites.append((node.lineno, "λογική", f"{SYM[type(node.op)]} → {SYM[new]}", (i, f)))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            sites.append((node.lineno, "λογική", "not x → x", (i, "drop_not")))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            def f(n):
                n.value = not n.value
            sites.append((node.lineno, "λογική", f"{node.value} → {not node.value}", (i, f)))
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            def f(n):
                n.value = n.value + 1
            sites.append((node.lineno, "σταθερά", f"{node.value} → {node.value + 1}", (i, f)))
        elif return_none and isinstance(node, ast.Return) and node.value is not None \
                and not (isinstance(node.value, ast.Constant) and node.value.value is None):
            def f(n):
                n.value = ast.Constant(None)
            sites.append((node.lineno, "επιστροφή", "return x → return None", (i, f)))

    mutants = []
    for k, (line, kind, desc, (i, f)) in enumerate(sorted(sites, key=lambda s: s[0]), 1):
        t2 = copy.deepcopy(tree)
        nodes2 = list(ast.walk(t2))
        target = nodes2[i]
        if f == "drop_not":
            parent = next(p for p in nodes2 for c in ast.iter_child_nodes(p) if c is target)
            for field, value in ast.iter_fields(parent):
                if value is target:
                    setattr(parent, field, target.operand)
                elif isinstance(value, list):
                    for m, item in enumerate(value):
                        if item is target:
                            value[m] = target.operand
        else:
            f(target)
        try:
            src = ast.unparse(ast.fix_missing_locations(t2))
        except Exception:  # noqa: BLE001  μια μετάλλαξη που δεν γράφεται ξανά σε κώδικα απλώς παραλείπεται
            continue
        mutants.append(Mutant(k, line, kind, desc, src))
    for n, m in enumerate(mutants, 1):
        m.id = n
    return mutants


def _clear_pycache(root: Path) -> None:
    for d in root.rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)


def run_tests(cmd: list[str], timeout: float) -> tuple[str, float]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    t0 = time.perf_counter()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return "timeout", time.perf_counter() - t0
    return ("passed" if r.returncode == 0 else "failed"), time.perf_counter() - t0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        print(__doc__)
        return 2
    cut = argv.index("--")
    cmd = argv[cut + 1:]
    ap = argparse.ArgumentParser(description="Mutation testing με μεταλλαγμένα από το AST")
    ap.add_argument("target", help="το αρχείο .py που μεταλλάσσεται")
    ap.add_argument("--list", action="store_true", help="μόνο η λίστα των μεταλλαγμένων")
    ap.add_argument("--only", help="μόνο αυτά τα μεταλλαγμένα, π.χ. 3,7,12")
    ap.add_argument("--lines", help="μόνο σε αυτές τις γραμμές, π.χ. 40-75")
    ap.add_argument("--timeout", type=float, default=0, help="όριο ανά εκτέλεση σε s (προεπιλογή: 5 × ο χρόνος χωρίς μετάλλαξη)")
    ap.add_argument("--return-none", action="store_true", help="και μεταλλάξεις return x → return None")
    ap.add_argument("--json", help="γράφει τα αποτελέσματα σε JSON")
    ap.add_argument("--diff", action="store_true", help="δείχνει τη γραμμή πριν και μετά για κάθε μεταλλαγμένο που επιζεί")
    args = ap.parse_args(argv[:cut])

    target = Path(args.target).resolve()
    original = target.read_text(encoding="utf-8")
    mutants = generate(target, args.return_none)
    if args.lines:
        a, _, b = args.lines.partition("-")
        mutants = [m for m in mutants if int(a) <= m.line <= int(b or a)]
    if args.only:
        wanted = {int(x) for x in args.only.split(",")}
        mutants = [m for m in mutants if m.id in wanted]
    src_lines = original.splitlines()

    if args.list:
        for m in mutants:
            print(f"M{m.id:03d}  γρ. {m.line:4d}  {m.kind:10s}  {m.desc:18s}  {src_lines[m.line - 1].strip()[:70]}")
        print(f"{len(mutants)} μεταλλαγμένα")
        return 0
    if not cmd:
        print("Λείπει η εντολή των tests μετά το '--'.")
        return 2

    root = target.parent
    while root.parent != root and not (root / "pyproject.toml").exists():
        root = root.parent
    _clear_pycache(root)
    status, base = run_tests(cmd, timeout=600)
    if status != "passed":
        print("Τα tests ΔΕΝ περνούν χωρίς μετάλλαξη. Διορθώστε τα (ή σημειώστε τα xfail) πριν το mutation testing.")
        return 2
    timeout = args.timeout or max(10.0, 5 * base)
    # Έλεγχος καναρίνι: αν τα tests περνούν ακόμη και όταν το αρχείο-στόχος σκάει στο import,
    # τότε δεν το φορτώνουν (π.χ. φορτώνουν άλλο αντίγραφο του πακέτου) και κάθε μετάλλαξη θα «επιζούσε».
    try:
        target.write_text('raise ImportError("minimut: έλεγχος καναρίνι")\n' + original, encoding="utf-8")
        _clear_pycache(root)
        canary, _ = run_tests(cmd, timeout)
    finally:
        target.write_text(original, encoding="utf-8")
        _clear_pycache(root)
    if canary == "passed":
        print("Τα tests περνούν ακόμη κι αν το αρχείο-στόχος δεν φορτώνεται: δεν ελέγχουν αυτό το αρχείο.\n"
              "Ελέγξτε ότι εισάγουν το αντίγραφο που μεταλλάσσεται (π.χ. pythonpath = [\"src\"] στο pyproject.toml,\n"
              "ή εγκατάσταση -e του ίδιου φακέλου), και ότι κάποιο test χρησιμοποιεί το module.")
        return 2
    print(f"Χωρίς μετάλλαξη: τα tests περνούν σε {base:.1f} s· όριο ανά μεταλλαγμένο {timeout:.0f} s.")
    print(f"{len(mutants)} μεταλλαγμένα στο {args.target}\n")

    backup = target.with_suffix(target.suffix + ".orig")
    backup.write_text(original, encoding="utf-8")
    try:
        for m in mutants:
            target.write_text(m.source, encoding="utf-8")
            _clear_pycache(root)
            result, m.seconds = run_tests(cmd, timeout)
            m.status = {"failed": "σκοτώθηκε", "timeout": "σκοτώθηκε (timeout)", "passed": "ΕΠΙΖΕΙ"}[result]
            print(f"M{m.id:03d}  γρ. {m.line:4d}  {m.desc:18s}  {m.status}")
            if args.diff and result == "passed":
                print(f"        πριν:  {src_lines[m.line - 1].strip()}")
    except KeyboardInterrupt:
        print("\nΔιακοπή.")
    finally:
        target.write_text(original, encoding="utf-8")
        backup.unlink(missing_ok=True)
        _clear_pycache(root)

    done = [m for m in mutants if m.status != "—"]
    killed = [m for m in done if m.status.startswith("σκοτώθηκε")]
    survived = [m for m in done if m.status == "ΕΠΙΖΕΙ"]
    score = len(killed) / len(done) if done else 0.0
    print(f"\nMutation score: {len(killed)}/{len(done)} = {score:.0%}")
    if survived:
        print("Επιζούν:")
        for m in survived:
            print(f"  M{m.id:03d}  γρ. {m.line:4d}  {m.desc:18s}  {src_lines[m.line - 1].strip()[:80]}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({
            "target": args.target, "command": cmd, "score": round(score, 4),
            "killed": len(killed), "survived": len(survived), "total": len(done),
            "mutants": [{"id": m.id, "line": m.line, "kind": m.kind, "change": m.desc, "status": m.status,
                         "code": src_lines[m.line - 1].strip()} for m in done],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
