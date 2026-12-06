import re

from typing import Tuple, Optional
from pycparser import c_parser
from pycparser.c_ast import FileAST

# Declarations for the supported header model. Unsupplied target-specific macros
# are checked separately before an analysis is considered complete.
HEADER_MODEL = {
    "stddef.h": "typedef unsigned long size_t; typedef long ptrdiff_t; typedef int wchar_t;",
    "stdint.h": "typedef signed char int8_t; typedef unsigned char uint8_t; typedef short int16_t; typedef unsigned short uint16_t; typedef int int32_t; typedef unsigned int uint32_t; typedef long long int64_t; typedef unsigned long long uint64_t;",
    "stdbool.h": "typedef _Bool bool;",
    "stdio.h": "int printf(const char *, ...); int scanf(const char *, ...);",
    "stdlib.h": "void *malloc(size_t); void free(void *); void exit(int);",
    "string.h": "void *memset(void *, int, size_t); void *memcpy(void *, const void *, size_t);",
    "wchar.h": "",
}
WORD_OR_LITERAL = re.compile(
    r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b[A-Za-z_]\w*\b"""
)
TOKEN = re.compile(
    r"""(?P<literal>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?P<block>/\*[\s\S]*?(?:\*/|\Z))|(?P<line>//[^\n]*)"""
)


def mask_comments(source: str) -> str:
    def mask(match):
        if match.lastgroup == "literal":
            return match.group()
        if match.lastgroup == "block" and not match.group().endswith("*/"):
            raise ValueError("Unterminated block comment")
        return re.sub(r"[^\r\n]", " ", match.group())

    return TOKEN.sub(mask, source)


class CParserService:
    @staticmethod
    def preprocess_and_clean(source_code: str) -> Tuple[str, Optional[str]]:
        if re.search(r"\\\r?\n|\?\?[/=]|%:", source_code):
            return (
                "",
                "Line splicing, trigraphs and directive digraphs require a build preprocessor.",
            )
        try:
            clean = mask_comments(source_code.replace("\r\n", "\n").replace("\r", "\n"))
        except ValueError as exc:
            return "", str(exc)
        lines = clean.split("\n")
        headers = set()
        macros = {}
        for i, line in enumerate(lines):
            if line.lstrip().startswith("#"):
                include = re.fullmatch(r"\s*#\s*include\s*<([\w.]+)>\s*", line)
                define = re.fullmatch(
                    r"\s*#\s*define\s+([a-zA-Z_]\w*)\s+(0[xX][\da-fA-F]+|\d+)([uUlL]*)\s*",
                    line,
                )
                if include and include[1] in HEADER_MODEL:
                    headers.add(include[1])
                    if include[1] in {
                        "stddef.h",
                        "stdio.h",
                        "stdlib.h",
                        "string.h",
                        "wchar.h",
                    }:
                        macros["NULL"] = "0   "
                elif (
                    define
                    and len(define[2] + define[3]) <= len(define[1])
                    and define[1] not in macros
                ):
                    macros[define[1]] = (define[2] + define[3]).ljust(len(define[1]))
                else:
                    return (
                        "",
                        f"Unsupported preprocessing at original line {i + 1}: {line.strip()[:120]}",
                    )
                lines[i] = ""
            elif macros:
                lines[i] = WORD_OR_LITERAL.sub(lambda m: macros.get(m[0], m[0]), line)
        if headers & {"stdio.h", "stdlib.h", "string.h", "wchar.h"}:
            headers.add("stddef.h")
        # Line markers reset pycparser coordinates to the uploaded text.
        prefix = "\n".join(HEADER_MODEL[h] for h in HEADER_MODEL if h in headers)
        return mask_comments(prefix) + "\n#line 1\n" + "\n".join(lines), None

    @staticmethod
    def parse_code(
        source_code: str, file_name: str = "source.c"
    ) -> Tuple[Optional[FileAST], Optional[str]]:
        if not source_code.strip():
            return None, "Source file is empty."
        cleaned, error = CParserService.preprocess_and_clean(source_code)
        if error:
            return None, error
        try:
            ast = c_parser.CParser().parse(cleaned, filename=file_name)
            if clean_prefix := cleaned.split("\n#line 1\n", 1)[0].strip():
                # Synthetic declarations are parsing aids, never source evidence.
                ast.ext = ast.ext[len(c_parser.CParser().parse(clean_prefix).ext) :]
            return ast, None
        except Exception as exc:
            return None, f"C parsing error: {exc}"

    @staticmethod
    def adjust_line(line: int) -> int:
        return line
