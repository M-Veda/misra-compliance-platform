"""
validate_750_file.py — Validation script for a synthetic C file with 750 expected findings.
Checks one generated translation unit, batch application, re-analysis and native C99 syntax.
"""

import re
import shutil
import sys
import os
import time
import tracemalloc
import subprocess

# Ensure backend modules can be imported
sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from backend.services.analysis import analyze, compare
from backend.services import patch_engine


def generate_750_violation_c_file() -> str:
    """Generates repeated synthetic modules expected to trigger 750 findings."""
    lines = ["int printf(const char *format, ...);", ""]
    # We create 125 module blocks (each module generates 6 violations: 8.7 x2, 8.4, 2.7, 14.4, 12.1)
    for m in range(125):
        # Rule 8.7 & Rule 8.4: global vars & functions without prototypes
        lines.append(f"int g_mod_{m}_status = 0;")
        lines.append(f"int g_mod_{m}_val = 10;")
        lines.append("")
        lines.append(f"int process_mod_{m}(int unused_arg, int input_val) {{")
        lines.append(f"    int uninit_var;")
        lines.append(f"    short narrow_s = (short)input_val;")
        lines.append(f"    int prec_res = input_val + 5 * 2;")
        lines.append(f"    g_mod_{m}_status = g_mod_{m}_status + 1;")
        lines.append(f"    if (g_mod_{m}_status) {{")
        lines.append(f"        g_mod_{m}_val = g_mod_{m}_val + prec_res;")
        lines.append(f"    }}")
        lines.append(f"    int dead_code_expr = 999;")
        lines.append(f"    return g_mod_{m}_val;")
        lines.append(f"}}")
        lines.append("")

    return "\n".join(lines)


def run_validation():
    """Validate the full bulk result and fail the process if an invariant is broken."""
    source = generate_750_violation_c_file()
    name = "large_750.c"
    print(f"{len(source.splitlines())} source lines, Python {sys.version.split()[0]}")
    tracemalloc.start()
    start = time.perf_counter()
    baseline = analyze(source, name)
    assert baseline.analysis_complete, baseline.error or baseline.rule_failures
    assert len(baseline.violations) == 750
    result = patch_engine.apply_bulk(source, baseline.violations, baseline=baseline)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert result.success and result.parse_valid, result.error
    assert result.ops_applied == 500
    assert "static static" not in result.patched_source
    definitions = re.findall(
        r"int process_mod_(\d+)\(int unused_arg, int input_val\)\s*\{",
        result.patched_source,
    )
    assert list(map(int, definitions)) == list(range(125))
    final = analyze(result.patched_source, name, previews=False)
    assert final.analysis_complete and len(final.violations) == 250
    assert not compare(baseline, final)
    print(
        f"750 findings, {result.ops_applied} verified operations, {len(final.violations)} remaining; definitions and order verified."
    )
    for name in ("gcc", "clang"):
        compiler = shutil.which(name)
        if compiler:
            subprocess.run(
                [compiler, "-std=c99", "-fsyntax-only", "-x", "c", "-"],
                input=result.patched_source,
                text=True,
                check=True,
            )
            print(f"{name} C99 syntax check passed.")
        else:
            print(f"{name} unavailable.")
    print(
        f"Elapsed {time.perf_counter() - start:.2f}s; peak traced Python allocations {peak / (1024**2):.2f} MiB."
    )


if __name__ == "__main__":
    run_validation()
