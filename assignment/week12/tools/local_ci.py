"""Τρέχει τοπικά τα βήματα `run:` μιας ροής GitHub Actions και ελέγχει τη ροή για συνηθισμένες παγίδες.

Χρήση (από τη ρίζα του αποθετηρίου, με ενεργό το venv):

    pip install pyyaml
    python local_ci.py .github/workflows/quality.yml               # έλεγχος και εκτέλεση
    python local_ci.py .github/workflows/quality.yml --lint-only   # μόνο ο έλεγχος της ροής
    python local_ci.py .github/workflows/quality.yml --keep-going  # συνεχίζει μετά από αποτυχία
    python local_ci.py .github/workflows/quality.yml --job quality  # μόνο ένα job

Τι κάνει και τι όχι:
- Εκτελεί μόνο τα βήματα με `run:`, με τη σειρά, στο τρέχον venv. Τα βήματα με
  `uses:` (checkout, setup-python, upload-artifact) παραλείπονται: τοπικά ο
  κώδικας και η Python υπάρχουν ήδη.
- Το `${{ matrix.python-version }}` γίνεται η έκδοση του τρέχοντος interpreter.
  Τα άλλα `${{ ... }}` μένουν όπως είναι, με προειδοποίηση.
- Τηρεί τα `working-directory` και `env` της ροής, του job και του βήματος.
- Τα βήματα με πολλές γραμμές τρέχουν με bash, αν υπάρχει (στα Windows, το bash
  του Git for Windows). Αλλιώς τρέχουν μία γραμμή τη φορά.
- Δεν αντικαθιστά το GitHub: τα αρχεία που αγνοεί το git υπάρχουν τοπικά αλλά
  όχι στον runner, και ο runner είναι Ubuntu.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("Χρειάζεται το PyYAML: pip install pyyaml")

EXPR = re.compile(r"\$\{\{\s*([^}]*?)\s*\}\}")


def lint(wf: dict, text: str) -> list[tuple[str, str]]:
    """Επιστρέφει (επίπεδο, μήνυμα) για ό,τι κάνει τη ροή να μην μπορεί να αποτύχει ή να είναι επισφαλής."""
    out = []
    on = wf.get("on", wf.get(True, {}))  # το PyYAML διαβάζει το "on:" ως True
    if isinstance(on, str):
        on = {on: None}
    elif isinstance(on, list):
        on = {k: None for k in on}
    if set(on) <= {"schedule", "workflow_dispatch"}:
        out.append(("ΣΗΜΕΙΩΣΗ", "Ροή μόνο με schedule ή workflow_dispatch: δεν μπορεί να είναι υποχρεωτική για τον κορμό."))
    else:
        if "pull_request" not in on:
            out.append(("ΣΦΑΛΜΑ", "Η ροή δεν τρέχει σε pull_request: ο κανόνας του κορμού δεν έχει αποτέλεσμα να ελέγξει."))
        if "push" not in on:
            out.append(("ΠΡΟΣΟΧΗ", "Η ροή δεν τρέχει σε push."))
    if "permissions" not in wf:
        out.append(("ΠΡΟΣΟΧΗ", "Δεν ορίζονται permissions· προτιμήστε το ελάχιστο, π.χ. permissions: {contents: read}."))
    for n, line in enumerate(text.splitlines(), 1):
        s = line.split("#", 1)[0]
        if re.search(r"continue-on-error:\s*true", s):
            out.append(("ΣΦΑΛΜΑ", f"γρ. {n}: continue-on-error: true· η αποτυχία δεν κοκκινίζει τη ροή."))
        if re.search(r"\|\|\s*(true|exit 0|:)\b", s):
            out.append(("ΣΦΑΛΜΑ", f"γρ. {n}: '|| true'· η αποτυχία της εντολής αγνοείται."))
        if "--exit-zero" in s:
            out.append(("ΣΦΑΛΜΑ", f"γρ. {n}: --exit-zero· τα ευρήματα δεν αποτυγχάνουν τη ροή."))
        if re.search(r"fail-under[= ]0(\.0+)?\b", s):
            out.append(("ΣΦΑΛΜΑ", f"γρ. {n}: κατώφλι κάλυψης 0."))
        m = re.search(r"uses:\s*([\w./-]+)@(\S+)", s)
        if m and m.group(2) in ("main", "master", "latest", "HEAD"):
            out.append(("ΠΡΟΣΟΧΗ", f"γρ. {n}: το {m.group(1)} δεν είναι καρφωμένο σε έκδοση ({m.group(2)})."))
    for jname, job in (wf.get("jobs") or {}).items():
        if job.get("continue-on-error") is True:
            out.append(("ΣΦΑΛΜΑ", f"job {jname}: continue-on-error σε όλο το job."))
        if not any("setup-python" in str(st.get("uses", "")) for st in job.get("steps", [])):
            out.append(("ΠΡΟΣΟΧΗ", f"job {jname}: χωρίς actions/setup-python· η έκδοση της Python είναι όποια έχει ο runner."))
        for st in job.get("steps", []):
            cond = str(st.get("if", ""))
            if "always()" in cond and "run" in st and "upload" not in str(st.get("name", "")).lower():
                out.append(("ΠΡΟΣΟΧΗ", f"job {jname}: βήμα '{st.get('name', st['run'][:30])}' με if: always()· σκόπιμο;"))
    return out


def subst(cmd: str, warn: set[str]) -> str:
    py = ".".join(platform.python_version_tuple()[:2])

    def repl(m: re.Match) -> str:
        e = m.group(1)
        if e in ("matrix.python-version", "matrix.python"):
            return py
        warn.add(e)
        return m.group(0)

    return EXPR.sub(repl, cmd)


def run_step(cmd: str, cwd: Path, env: dict[str, str]) -> int:
    lines = [ln for ln in cmd.strip().splitlines() if ln.strip()]
    bash = shutil.which("bash")
    if bash and (len(lines) > 1 or os.name != "nt"):
        return subprocess.run([bash, "-e", "-o", "pipefail", "-c", cmd], cwd=cwd, env=env).returncode
    for ln in lines:
        rc = subprocess.run(ln, shell=True, cwd=cwd, env=env).returncode
        if rc:
            return rc
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Τοπική εκτέλεση των βημάτων run: μιας ροής GitHub Actions")
    ap.add_argument("workflow")
    ap.add_argument("--job", help="μόνο αυτό το job")
    ap.add_argument("--lint-only", action="store_true")
    ap.add_argument("--keep-going", action="store_true")
    ap.add_argument("--root", default=".", help="η ρίζα του αποθετηρίου (προεπιλογή: τρέχων φάκελος)")
    args = ap.parse_args(argv)

    text = Path(args.workflow).read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    problems = lint(wf, text)
    print(f"Ροή: {wf.get('name', args.workflow)}")
    for level, msg in problems:
        print(f"  [{level}] {msg}")
    if not problems:
        print("  Κανένα πρόβλημα στον έλεγχο της ροής.")
    if args.lint_only:
        return 1 if any(lv == "ΣΦΑΛΜΑ" for lv, _ in problems) else 0

    root = Path(args.root).resolve()
    base_env = {**os.environ, **{k: str(v) for k, v in (wf.get("env") or {}).items()}}
    wf_wd = ((wf.get("defaults") or {}).get("run") or {}).get("working-directory")
    results = []
    unresolved: set[str] = set()
    failed = False
    for jname, job in (wf.get("jobs") or {}).items():
        if args.job and jname != args.job:
            continue
        print(f"\n== job {jname} (Python {platform.python_version()}) ==")
        job_env = {**base_env, **{k: str(v) for k, v in (job.get("env") or {}).items()}}
        job_wd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", wf_wd)
        for i, st in enumerate(job.get("steps", []), 1):
            name = st.get("name") or (st.get("run", "").strip().splitlines() or [st.get("uses", "")])[0][:60]
            if "run" not in st:
                print(f"-- [{i}] {name}: παραλείπεται ({st.get('uses', 'χωρίς run')})")
                continue
            if failed and not args.keep_going:
                results.append((jname, name, "δεν έτρεξε", 0.0))
                continue
            wd = st.get("working-directory", job_wd)
            cwd = (root / subst(wd, unresolved)) if wd else root
            env = {**job_env, **{k: str(v) for k, v in (st.get("env") or {}).items()}}
            cmd = subst(st["run"], unresolved)
            print(f"-- [{i}] {name}\n   $ {cmd.strip().splitlines()[0]}{' …' if len(cmd.strip().splitlines()) > 1 else ''}"
                  f"   (στο {cwd.relative_to(root) if cwd != root else '.'})")
            t0 = time.perf_counter()
            rc = run_step(cmd, cwd, env)
            dt = time.perf_counter() - t0
            ok = rc == 0
            results.append((jname, name, "OK" if ok else f"ΑΠΕΤΥΧΕ ({rc})", dt))
            failed = failed or not ok

    print("\n== Σύνοψη ==")
    for jname, name, status, dt in results:
        print(f"  {status:14s} {dt:6.1f} s  {jname} · {name}")
    if unresolved:
        print(f"  (εκφράσεις που δεν αντικαταστάθηκαν τοπικά: {', '.join(sorted(unresolved))})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
