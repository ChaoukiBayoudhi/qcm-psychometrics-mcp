"""MCP server exposing qcm-psychometrics-mcp tools via FastMCP (stdio)."""

from __future__ import annotations

import json
import sys
from typing import Any

from .engine import audit_bank, diagnose_response, export_bank, load_qcm_bank


def _create_fastmcp_server() -> Any:
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "The 'mcp' package is required to run the MCP server. "
            "Install it with: pip install -e '.[mcp]' "
            "or use the zero-dependency CLI: qcm-psychometrics-cli"
        ) from exc

    mcp = FastMCP("qcm-psychometrics-mcp")

    @mcp.tool()
    def tool_audit_qcm_bank(bank_json_path: str) -> str:
        """Audit a QCM bank for misconception mapping, length symmetry, blind-solver flaws, and key balance."""
        items = load_qcm_bank(bank_json_path)
        return json.dumps(audit_bank(items).to_dict(), indent=2)

    @mcp.tool()
    def tool_diagnose_qcm_response(bank_json_path: str, item_id: str, selected_key: str) -> str:
        """Return diagnostic misconception feedback for a student's selected option."""
        items = load_qcm_bank(bank_json_path)
        return json.dumps(diagnose_response(items, item_id, selected_key), indent=2)

    @mcp.tool()
    def tool_export_qcm_bank(bank_json_path: str, fmt: str = "amc") -> str:
        """Export a QCM bank to 'json', 'amc' (LaTeX AMC), 'moodle_xml', or 'qti'."""
        items = load_qcm_bank(bank_json_path)
        return export_bank(items, fmt)

    return mcp

def main(argv: list[str] | None = None) -> int:
    """Run the MCP server over stdio (default) or Streamable HTTP."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__ or "MCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "http"),
        default="stdio",
        help="MCP transport (default: stdio)",
    )
    parser.add_argument("--port", type=int, default=8000, help="HTTP port when --transport http")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host when --transport http")
    args = parser.parse_args(argv)

    try:
        server = _create_fastmcp_server()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.transport == "stdio":
        server.run()
        return 0

    # Streamable HTTP / SSE for remote connectors (ChatGPT, ngrok, etc.)
    run = getattr(server, "run", None)
    try:
        # Prefer FastMCP run(transport=...) when supported
        server.run(transport="streamable-http", host=args.host, port=args.port)
        return 0
    except TypeError:
        pass
    try:
        server.run(transport="sse", host=args.host, port=args.port)
        return 0
    except TypeError:
        print(
            "This mcp version does not support HTTP/SSE transport via run(). "
            "Upgrade mcp>=1.2.0 or use integrations/chatgpt/http_bridge.py.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
