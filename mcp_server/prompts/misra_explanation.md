At {file}, line {line}, column {column}, rule {rule_number} flags this C statement:
{code_snippet}
{reason}
The parser observed a {ast_node_type} in {scope_name}: {ast_evidence}.
{suggested_fix}
Nearby source:
{source_code}

Explain this finding to its developer in one short sentence per field. Identify the offending expression, interpret the supplied node, explain the proposed edit, and give one specific verification step. If no alternative is supported, use an empty list. Only the source and the static diagnostic have been observed.
