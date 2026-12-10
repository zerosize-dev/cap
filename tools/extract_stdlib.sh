#!/usr/bin/env sh
# Extract an embedded stdlib module's .rls source from the installed rul-mcp (MCP stdio).
#   tools/extract_stdlib.sh json_tape > bench/baseline/json_tape.rls
set -eu
MOD="${1:?usage: extract_stdlib.sh <module>}"
MCP="${RUL_MCP:-$(command -v rul-mcp || echo "$HOME/.local/bin/rul-mcp")}"
printf '%s\n%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"extract","version":"1"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"rul_isa_reference\",\"arguments\":{\"stdlib_module\":\"$MOD\",\"include_source\":true}}}" |
  "$MCP" 2>/dev/null | python3 -c '
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m.get("id") != 2:
        continue
    text = "".join(c.get("text", "") for c in m["result"]["content"])
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    def find(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and v.lstrip().startswith("#") and "\ncap " in v:
                    return v
                r = find(v)
                if r: return r
        if isinstance(o, list):
            for v in o:
                r = find(v)
                if r: return r
    src = find(obj) if obj is not None else None
    if src is None:
        i = text.find("# Rul")
        src = text[i:] if i >= 0 else text
    src = "\n".join(l for l in src.splitlines() if not l.startswith("```")) + "\n"
    sys.stdout.write(src)
'
