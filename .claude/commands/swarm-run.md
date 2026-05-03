---
description: Fan a prompt to multiple engines. Auto-shows per-engine response sizes after.
argument-hint: <prompt-file> [engine,engine,...]
---

Parse `$ARGUMENTS`:
- First word: prompt file path. If missing, fail with usage.
- Remainder (optional): comma-separated engine list. Default: `deepseek,xai,kilo`.

Run:
```
python tools/swarm/swarm_run.py --prompt-file <prompt> --engines <engines> --max-parallel 4
```

After the run completes, immediately run:
```
python tools/swarm/swarm_inspect.py --latest
```

The inspector output is the user's signal:
- **HEALTHY** = ≥1KB response, parses fine.
- **SHORT** = <1KB, suspicious for substantive prompts.
- **TINY** = <200B, almost certainly garbage.
- **ZERO** = process produced no output.
- **CREDITS?** = response looks like an "out of credits" / quota / billing error.
- **AUTH?** = 401/403/unauthorized indicators.
- **TUI_ONLY** = freebuff banner only, no model engagement.
- **PARSE_FAILED** = worker fell back to stub envelope.
- **TRUNCATED?** = response ends mid-token.

Show the table verbatim. Don't restate or summarize the engines — let the user read response sizes and suspect flags directly.

If any engine returns ZERO or TINY, suggest one re-run command:
```
python tools/swarm/worker_runner.py --engine <eng> --prompt-file <prompt> --out-file swarm_runs/_retry/<eng>.json
```
