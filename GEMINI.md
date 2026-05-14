# Agentpack Gemini Extension

Use the bundled local MCP tools for repository preflight, context budget estimation and task routing.

Safety rules:

- Keep work local unless the user asks to publish.
- Do not read, print, copy or transmit secrets.
- Do not create `.env` files.
- Do not overwrite files unless the user explicitly requests it.
- Prefer read-only tool calls before generating reports.

