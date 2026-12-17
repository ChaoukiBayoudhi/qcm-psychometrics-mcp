#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
pip install -e "$ROOT.[mcp]"
claude mcp add qcm-psychometrics-mcp -- python3 -m qcm_psychometrics_mcp.server
mkdir -p "$HOME/.claude/skills/qcm-psychometrics-mcp"
cp "$ROOT/skill/SKILL.md" "$HOME/.claude/skills/qcm-psychometrics-mcp/SKILL.md"
echo "Installed qcm-psychometrics-mcp for Claude Code."
