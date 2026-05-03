---
description: Run a multi-turn chain (priming → analysis → critique → final) declared in YAML.
argument-hint: <yaml-config>
---

Run:
```
python tools/swarm/swarm_followup.py --config $ARGUMENTS
```

After completion, run:
```
python tools/swarm/swarm_inspect.py --latest
```

Show both outputs. The user wants to see (a) how each turn went (chain summary) and (b) the response size + suspect flags per turn.

If `$ARGUMENTS` is empty, fail with usage:
```
/swarm followup tools/swarm/examples/forex_deep_dive.yaml
```
List `tools/swarm/examples/*.yaml` so they can pick.
