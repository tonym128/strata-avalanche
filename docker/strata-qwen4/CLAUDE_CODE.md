# Claude Code against the local Strata server

`claude-strata` runs Claude Code against this stack's Anthropic-compatible endpoint instead of your Claude
subscription. Your subscription login is untouched — the wrapper only sets `ANTHROPIC_*` variables inside the
session it starts. Normal `claude` keeps working exactly as before.

## Put it on your PATH

```sh
ln -sfn "$HOME/Projects/strata/docker/strata-qwen4/claude-strata" "$HOME/.local/bin/claude-strata"
```

(The script follows the symlink back here to find the `.env`, so the link can live anywhere.)

## The workflow

| Command | What it does |
| --- | --- |
| `claude` | normal Claude Code on your subscription |
| `claude-strata` | a new session on Qwen4-35B-A3B, served by this stack |
| `claude-strata -c` | continue your most recent conversation on Qwen4 |
| `claude-strata --resume` | pick a conversation to continue on Qwen4 |

The pattern this is built for: work on the subscription, hit "You've hit your limit", then run
`claude-strata -c` in the same project folder. Session history is local, so the conversation continues on the
local model and nothing is lost; when the window resets, go back to plain `claude`. The first request after
the switch re-reads the whole history without prompt cache — at local speeds that is a few seconds of
prefill, not a real cost.

## Why the switch is manual

Claude Code cannot fail over to another provider on its own when you run out of tokens:

- its `fallbackModel` chain never switches on rate-limit, billing or usage errors — those are excluded by
  design (code.claude.com/docs/en/model-config, "Fallback model chains");
- the API endpoint (`ANTHROPIC_BASE_URL`) is fixed at startup, and one session cannot mix providers;
- the built-in usage-limit behaviour (`autoContinueAtUsageLimit`, `/rate-limit-options`) waits for the reset
  and then continues — it does not change provider.

So "resume the same session in the wrapper" is the closest thing to automatic. If you ever move to API-key
billing, a routing proxy in front (LiteLLM with `fallbacks` pointing at `http://127.0.0.1:8090/v1`) can flip
to local automatically on insufficient-credit or rate-limit errors. With a subscription that is not
possible; the wrapper is the whole story.

## What the wrapper sets

| Variable | Value | Why |
| --- | --- | --- |
| `ANTHROPIC_BASE_URL` | `http://127.0.0.1:8090` | the server root; Claude Code appends `/v1/messages` |
| `ANTHROPIC_AUTH_TOKEN` | the `.env` `API_KEY` | sent as `Authorization: Bearer`, which is what the server expects |
| `ANTHROPIC_MODEL` + `ANTHROPIC_DEFAULT_{HAIKU,SONNET,OPUS}_MODEL` | `qwen4-35b-a3b` | every model slot, so background requests and `/model` switches stay local |
| `CLAUDE_CODE_MAX_CONTEXT_TOKENS` | `131072` | required with a custom endpoint (Strata's connect docs); see below |

Overrides: export `STRATA_URL`, `STRATA_API_KEY`, `STRATA_PORT`, `STRATA_MODEL` or `STRATA_CONTEXT` before
running, or set them in `.env`. An exported `ANTHROPIC_API_KEY` is deliberately removed inside the wrapper so
a real Anthropic key can't win over the local server.

## Context size

The server's `MAX_CONTEXT` defaults to 262144, but the wrapper assumes 131072. Your own research
(`../../reports/Qwen 35B A3B on RX 9070 XT.md`, long-context rows) flags out-of-memory risk at very long
agent contexts; the fork's expert cache may behave differently, so measure. Raise `STRATA_CONTEXT` only if
long runs stay stable, and keep it at or below what the server was started with.

## Check it

```sh
curl -s http://127.0.0.1:8090/health                          # stack up?
key=$(sed -n 's/^API_KEY=//p' .env | tail -n1)                # key read without printing it
curl -s http://127.0.0.1:8090/v1/messages \
  -H "Authorization: Bearer $key" -H 'content-type: application/json' \
  -d '{"model":"qwen4-35b-a3b","max_tokens":64,"messages":[{"role":"user","content":"ping"}]}'
```

Verified 2026-12-13 against this stack: `/v1/messages` answers 200 with Claude Code 2.1.346.

Two things to know when you first run it:

- The model thinks by default (responses start with a `thinking` block). Claude Code renders that fine, but
  keep `max_tokens` in hand-rolled curl tests generous enough for the thinking to finish.
- Claude Code leans hard on tool calling. Give the first local session a simple task and watch that edits and
  commands actually execute before trusting it with a long run.

Also remember the GPU is shared: per `compose.yml`, `sovereign-forge-llama` holds the VRAM and only one of
the two stacks can run at a time. If `claude-strata` can't connect, check the health endpoint first.
