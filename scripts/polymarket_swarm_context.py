#!/usr/bin/env python3
"""
Inject Polymarket context into swarm prompts.
Called by .ruflo/orchestrator.py before sending prompts to agents.
"""

import sys
sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca')

from alpha_engine.polymarket_swarm_integration import format_for_swarm_prompt, get_swarm_context
import json

if __name__ == "__main__":
    # Read context for specific symbol if provided
    symbol = sys.argv[1] if len(sys.argv) > 1 else None
    
    context = get_swarm_context(symbol=symbol)
    formatted = format_for_swarm_prompt(context)
    
    # Output to stdout for shell capture
    sys.stdout.write(formatted)
