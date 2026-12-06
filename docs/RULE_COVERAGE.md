# Verified rule coverage

The registry in `backend/rules/__init__.py` contains **10 visitors: seven Required and three Advisory**. No Mandatory rules are registered. All ten are **partial implementations**. Descriptions below summarize code behavior, not the normative MISRA standard.

| Rule | Class | Detection and limits | Automatic proposal and limits |
| --- | --- | --- | --- |
| 2.2 | Required | Selected discarded constants/scalar reads/pure expressions; simple local termination tracking. Not general dead-store or reachability analysis. | Remove recognized isolated expressions; withhold volatile/ambiguous types and unsupported layouts. |
| 2.7 | Advisory | Unused named parameters, with scope/shadowing and struct member-name handling. | Insert `(void)param;` for a recognized body; volatile/ambiguous layouts remain manual. |
| 7.1 | Required | Octal integer AST tokens and suffixes; not octal escape sequences. | Decimal conversion preserving suffix. Unsuffixed values above 32767 require target review. |
| 8.4 | Required | Compatible preceding declarations for external function definitions, excluding static functions/main. Not complete external object/type-compatibility coverage. | Add a prototype for supported one-line definitions; conflicting declarations remain manual. |
| 8.7 | Advisory | Candidate non-static/non-extern globals used in the current translation unit. No full cross-file analysis or equivalent function-linkage checker. | Add `static` to recognized initialized scalars with `main` and external-use guards. These heuristics cannot prove absence of external consumers. |
| 10.3 | Required | Selected initializations/assignments/returns using modeled widths/categories; some array/aggregate support. Incomplete typedef, promotion, pointer and target ABI modeling. | Explicit casts only for recognized conversions with no modeled width loss. True narrowing remains manual; casts are not general compliance proofs. |
| 12.1 | Advisory | Selected mixed-precedence binary expressions with recoverable same-line spans; complex/multiline cases can be missed. | Parenthesize the exact recognized child expression. |
| 14.4 | Required | Selected if/while/do/for conditions; recognizes comparisons, logical operators and some Boolean declarations/casts. Limited complex type/return inference. | Compare supported scalar/binary expressions with zero; unsupported forms remain manual. |
| 16.3 | Required | Nonempty switch clauses without a final unconditional break, including trailing compound statements. Not full control-flow analysis; returns/gotos are not treated as final breaks. | Supported simple calls can be rewritten, sometimes copying literal-argument successor calls before a break to preserve straight-line fall-through. Complex cases remain manual. |
| 16.4 | Required | Each switch must have its own default; nested switch defaults do not satisfy outer switches. | Insert `default: break;` at a recognized opening; does not invent application error handling. |

Evidence: `backend/rules/rule_<number>.py`, `backend/services/patch_engine.py`, and tests in `test_rules.py`, `test_rule_verification.py`, `test_patch_engine.py` and `test_mcp_workflow.py` under `backend/tests/`. Passing selected fixtures does not establish exhaustive coverage.

## Input restrictions

The parser preserves line positions while masking comments and replacing supported directives. It models selected declarations from `stddef.h`, `stdint.h`, `stdbool.h`, `stdio.h`, `stdlib.h`, `string.h` and `wchar.h`; it does not parse complete system headers.

Only a restricted class of integer object-like macros is expanded. Redefinitions, function-like macros, conditional preprocessing, custom quoted includes, unmodeled headers, line splicing and certain alternative preprocessing spellings are unsupported. Such input is reported as incomplete/error rather than full compliance. No `compile_commands.json` or full build preprocessing is implemented.

Folder mode analyzes translation units independently. Peer-source symbol matching guards some linkage edits but is not whole-program analysis; unuploaded files/libraries remain unknown.

## Unsupported scope

Fixtures mentioning rules 9.1, 15.5 or 17.7 are not registered rule support. Other MISRA rules/directives, certification, formal proof, target ABI validation and deviation approval are not implemented. Optional host syntax checks do not validate runtime behavior or full MISRA compliance. Review proposals in the actual target project.
