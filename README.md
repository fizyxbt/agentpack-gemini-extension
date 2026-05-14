# agentpack-gemini-extension

`agentpack-gemini-extension` is a Gemini CLI extension for local AI coding-agent workflows. It bundles a dependency-free stdio MCP server and slash commands for preflight, context budget and task routing.

It is designed for users who want Gemini CLI to coordinate with Codex, Claude, Kimi-style auditors, Hermes-style orchestrators and other agent tools without sending repository content to an external service.

## Install

Install from GitHub:

```sh
gemini extensions install https://github.com/fizyxbt/agentpack-gemini-extension
```

For local development:

```sh
gemini extensions link .
```

Restart Gemini CLI after install or update.

## Commands

- `/agentpack:preflight <path>` asks Gemini to call the local `agentpack_preflight` MCP tool.
- `/agentpack:budget <path>` asks Gemini to call the local `agentpack_budget` MCP tool.
- `/agentpack:route <task-file>` asks Gemini to call the local `agentpack_route` MCP tool.

## Privacy

`agentpack-gemini-extension` runs locally. It does not collect user data, read browser profiles, access cloud accounts or inspect directories outside the path or task file passed to a tool.

## Security

The bundled MCP server reports local metadata and file size estimates. It does not include source file contents in generated reports. Do not put secrets, customer data, private screenshots or credentials in task descriptions or context files.

## No telemetry

`agentpack-gemini-extension` has no telemetry, analytics, tracking, crash reporting or usage reporting.

## Local-only behavior

`agentpack-gemini-extension` makes no network requests and sends no repository content anywhere. The extension starts a local stdio MCP server. Report writing is available only when a caller explicitly passes an output path.

## What files are generated

If a caller passes `out`, tools can generate:

- `.agentpack/PREFLIGHT.md`
- `.agentpack/BUDGET.md`
- `.agentpack/ROUTES.md`
- another local Markdown file if `out` is provided

No `.env` file is generated. No build folder, cache folder, log folder, dependency folder or analytics file is generated.

## Safe usage before running in a real repo

Run tools without `out` first. Review output for sensitive path names before sharing it with any agent. Commit or stash unrelated work before generating reports. Run `git status --short` after report generation and inspect generated Markdown before committing it. Use `force` only after reviewing what will be replaced.

## Development

```sh
python3 -m unittest discover -s tests
```

