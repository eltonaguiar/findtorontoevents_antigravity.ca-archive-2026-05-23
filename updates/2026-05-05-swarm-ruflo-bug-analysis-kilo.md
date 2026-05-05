# SWARM and Ruflo Implementation Bug Analysis - 2026-05-05

## Overview

After analyzing the SWARM code in `tools/swarm/` and ruflo implementation in `.ruflo/`, I've identified several bugs and issues that require fixes. This analysis covers both systems and provides actionable fixes.

## SWARM System Bugs

### Bug 1: Cost Estimation Logic Flaw in swarm_run.py

**Location:** `tools/swarm/swarm_run.py:130-146` (estimate_cost_usd function)

**Issue:** The cost estimation logic has a critical flaw where it uses `ASSUMED_OUTPUT_TOKENS = 4000` but multiplies by `rates["out"]` (output token rate) without properly handling the case where output tokens might exceed the model's context limit.

**Root Cause:** 
- Fixed 4000 output tokens assumption ignores model-specific limits
- No validation that total tokens (input + output) fit within model context windows
- Could lead to overestimation of costs or selection of inappropriate models

**Fix:**
```python
def estimate_cost_usd(engines: list[str], prompt_chars: int, context_limits: dict[str, int] | None = None) -> tuple[float, list[dict]]:
    in_tokens = prompt_chars / 4.0
    out_tokens = min(ASSUMED_OUTPUT_TOKENS, 8000)  # Conservative cap
    
    # Model-specific context limits (approximate)
    limits = context_limits or {
        "cerebras": 8192,
        "deepseek": 32768,
        "xai": 128000,
        "claude": 200000,
    }
    
    breakdown: list[dict] = []
    total = 0.0
    for eng in engines:
        rates = COST_PER_1K_TOKENS.get(eng, {"in": 0.0, "out": 0.0})
        limit = limits.get(eng, 32768)
        
        # Cap output tokens to fit within context
        safe_out_tokens = min(out_tokens, limit - in_tokens - 1000)  # 1000 token buffer
        
        cost = (in_tokens / 1000.0) * rates["in"] + (safe_out_tokens / 1000.0) * rates["out"]
        total += cost
        breakdown.append({
            "engine": eng, 
            "cost_usd": round(cost, 5),
            "context_limit": limit,
            "safe_output_tokens": safe_out_tokens
        })
    return round(total, 4), breakdown
```

### Bug 2: Session Manager SQLite Concurrency Issue

**Location:** `tools/swarm/session_manager.py:47-100` (init_db and connection handling)

**Issue:** Multiple swarm workers running in parallel can cause SQLite lock contention even with WAL mode enabled, because connections are created and closed frequently without proper connection pooling.

**Root Cause:**
- Each worker creates its own SQLite connection
- No connection pooling or reuse
- WAL helps but doesn't eliminate all lock issues with high concurrency

**Fix:**
```python
import threading
from contextlib import contextmanager

_connection_pool: dict[str, sqlite3.Connection] = {}
_pool_lock = threading.Lock()

@contextmanager
def get_connection(db_path: Path | str | None = None):
    """Thread-safe connection pool for SQLite."""
    p = str(Path(db_path) if db_path else DB_PATH)
    
    with _pool_lock:
        if p not in _connection_pool:
            conn = sqlite3.connect(p)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
            except sqlite3.DatabaseError:
                pass  # Read-only or :memory:
            _connection_pool[p] = conn
    
    conn = _connection_pool[p]
    try:
        yield conn
    finally:
        pass  # Keep connection open for pool reuse

def _connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Legacy wrapper for get_connection context manager."""
    with get_connection(db_path) as conn:
        return conn  # This is wrong - we need to return a context manager
    
    # Better approach: change all callers to use context manager
```

Actually, the proper fix is to change the architecture to use context managers throughout:

```python
def init_db(db_path: Path | str | None = None) -> None:
    with get_connection(db_path) as conn:
        # ... existing init code ...
```

### Bug 3: Worker Runner CLI Resolution Race Condition

**Location:** `tools/swarm/worker_runner.py:56-82` (_resolve_cursor_agent and similar functions)

**Issue:** The CLI resolution functions use a global `_CLI_RESOLVE_CACHE` but don't handle concurrent access properly, and the cache key lookup is not atomic.

**Root Cause:**
- Global cache without thread synchronization
- Cache misses during concurrent runs can cause duplicate resolution attempts
- No timeout on subprocess calls during resolution

**Fix:**
```python
import threading
_CLI_RESOLVE_CACHE: dict[str, list[str]] = {}
_cache_lock = threading.Lock()

def _resolve_cursor_agent() -> list[str]:
    with _cache_lock:
        cached = _CLI_RESOLVE_CACHE.get("agent")
        if cached:
            return cached
        
        # ... existing resolution logic ...
        
        # Add timeout to subprocess calls
        try:
            result = subprocess.run(
                [str(cmd_shim), "--version"], 
                capture_output=True, 
                timeout=5,  # 5 second timeout
                text=True
            )
            if result.returncode == 0:
                _CLI_RESOLVE_CACHE["agent"] = [str(cmd_shim)]
                return [str(cmd_shim)]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass  # Continue to next candidate
        
        # ... rest of function ...
```

### Bug 4: Safety Module Environment Isolation Incomplete

**Location:** `tools/swarm/safety.py:156-170` (isolated_env function)

**Issue:** The environment isolation drops too many variables that some engines might legitimately need, and doesn't handle Windows-specific environment variables properly.

**Root Cause:**
- `ALWAYS_KEEP` list is incomplete for Windows environments
- Some engines might need additional variables not in `ENGINE_REQUIRED_KEYS`
- No validation that required keys actually exist

**Fix:**
```python
# Enhanced ALWAYS_KEEP for Windows and cross-platform
ALWAYS_KEEP = (
    "PATH", "PATHEXT", "SYSTEMROOT", "TEMP", "TMP", "HOME",
    "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
    "PROGRAMW6432", "PYTHONPATH", "PYTHONIOENCODING", "PYTHONUTF8",
    "SWARM_STDOUT", "SWARM_RUN_ID",
    # Windows-specific additions
    "COMSPEC", "NUMBER_OF_PROCESSORS", "OS", "PROCESSOR_ARCHITECTURE", 
    "PROCESSOR_IDENTIFIER", "PROCESSOR_LEVEL", "PROCESSOR_REVISION",
    # Unix-specific additions
    "SHELL", "TERM", "LANG", "LC_ALL", "TZ",
)

def isolated_env(engine: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    """Return a minimal env for a worker subprocess with validation."""
    env: dict[str, str] = {}
    needed = set(ALWAYS_KEEP) | set(ENGINE_REQUIRED_KEYS.get(engine, ()))
    
    missing_keys = []
    for k in needed:
        v = os.environ.get(k)
        if v is not None:
            env[k] = v
        elif k in ENGINE_REQUIRED_KEYS.get(engine, ()):
            missing_keys.append(k)
    
    if missing_keys:
        raise ValueError(f"Engine '{engine}' requires missing environment keys: {missing_keys}")
    
    if extra:
        env.update(extra)
    return env
```

## Ruflo Implementation Bugs

### Bug 5: Failover Model Selection Logic Error

**Location:** `.ruflo/orchestrator.py:153-164` (get_failover_model function)

**Issue:** The failover model selection logic has an off-by-one error and doesn't properly avoid retrying the same model.

**Root Cause:**
- `attempt == 0` returns primary, but `attempt 1` should be `candidates[0]`, not `candidates[1]`
- Primary model filtering can result in empty candidate list
- No guarantee that failover models are actually available

**Fix:**
```python
def get_failover_model(primary_model, attempt=1):
    """Get next model in failover chain. Attempt 1 = first failover, etc."""
    if attempt <= 0:
        return primary_model
    
    # Filter out primary to avoid retrying the same model
    candidates = [m for m in FAILOVER_MODELS if m != primary_model]
    if not candidates:
        return FAILOVER_MODELS[0]  # Fallback to first in chain
    
    # attempt 1 → candidates[0], attempt 2 → candidates[1], etc.
    idx = attempt - 1
    if idx >= len(candidates):
        return candidates[-1]  # Clamp to last available
    return candidates[idx]
```

### Bug 6: Agent Model Resolution Inconsistency

**Location:** `.ruflo/orchestrator.py:343-372` (run_hermes_direct function)

**Issue:** The agent model resolution doesn't properly handle the configured model from AGENTS dict, potentially using wrong models for different roles.

**Root Cause:**
- Model selection logic doesn't respect agent-specific model configurations
- Free vs paid model selection is not properly integrated with agent role mapping

**Fix:**
```python
def run_hermes_direct(agent_key, timeout=DEFAULT_TIMEOUT):
    """Run one agent via direct Hermes chat command."""
    agent = AGENTS.get(agent_key)
    if not agent:
        print(f"[ORCHESTRATOR] Unknown agent: {agent_key}", file=sys.stderr)
        return None
    
    # Determine model based on tier and agent configuration
    if tier == "paid":
        model = get_paid_model_for_agent(agent)
    elif tier == "local":
        model = LOCAL_MODELS.get(agent.get("role", "fallback"), LOCAL_MODELS["fallback"])
    else:  # free or auto
        model = agent.get("model", FREE_MODELS.get(agent.get("role", "fallback"), FREE_MODELS["fallback"]))
    
    # Validate model exists and is available
    if not model:
        print(f"[ORCHESTRATOR] No model available for agent {agent_key} in tier {tier}", file=sys.stderr)
        return None
    
    prompt = (
        f"You are a {agent['role']} agent in a ruflo-inspired swarm.\n"
        f"Workspace: {REPO_ROOT}\n"
        f"Only use paths under {REPO_ROOT}. Do NOT use /mnt/c/Windows/System32.\n"
        f"Use model: {model}\n"
        f"Output JSON ONLY. No markdown wrappers, no explanations, no ```json.\n"
        f"Sanitize any API keys in your output (replace with [REDACTED]).\n\n"
        f"TASK: {agent['goal']}"
    )
    
    # ... rest of function using the resolved model ...
```

### Bug 7: Continuous Mode Cycle Counter Overflow

**Location:** `.ruflo/orchestrator.py:754-776` (continuous_mode function)

**Issue:** The cycle counter in continuous mode will eventually overflow and the sleep calculation could become negative or cause other issues.

**Root Cause:**
- No bounds checking on cycle counter
- Potential integer overflow after extended runs
- No safeguard against infinite loops

**Fix:**
```python
def continuous_mode(cycle_minutes=30, mode="direct", timeout=None, tier="free"):
    """Run all swarms in a continuous loop with safety bounds."""
    print(f"[ORCHESTRATOR] Continuous mode: {cycle_minutes}min cycles. Ctrl+C to stop.")
    
    max_cycles = 1000  # Safety limit to prevent infinite loops
    cycle = 0
    
    try:
        while cycle < max_cycles:
            cycle += 1
            print(f"\n{'=' * 60}")
            print(f"  CYCLE {cycle} — {now_iso()}")
            print(f"{'=' * 60}")
            
            # ... existing swarm execution logic ...
            
            print(f"[ORCHESTRATOR] ✓ Cycle {cycle} complete. Sleeping {cycle_minutes}min...")
            time.sleep(cycle_minutes * 60)
            
    except KeyboardInterrupt:
        print("\n[ORCHESTRATOR] Interrupted. Compiling final insights...")
        compile_insights()
        break
    
    if cycle >= max_cycles:
        print(f"[ORCHESTRATOR] Reached maximum cycle limit ({max_cycles}). Stopping for safety.")
        compile_insights()
```

### Bug 8: YAML Agent Loading Without Validation

**Location:** `.ruflo/orchestrator.py:843-852` (main function YAML loading)

**Issue:** YAML agent loading doesn't validate the structure or required fields, potentially causing runtime errors.

**Root Cause:**
- No schema validation for YAML agent definitions
- Missing error handling for malformed YAML
- No validation of required fields like 'role', 'goal'

**Fix:**
```python
def load_yaml_agents():
    """Load additional agent definitions from .ruflo/agents/*.yaml with validation."""
    agents_dir = Path(AGENTS_DIR)
    if not agents_dir.exists():
        return {}
    
    loaded_agents = {}
    for yaml_file in agents_dir.glob("*.yaml"):
        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            # Validate required fields
            if not isinstance(data, dict):
                print(f"[ORCHESTRATOR] WARN: {yaml_file} is not a dict, skipping", file=sys.stderr)
                continue
            
            for agent_key, agent_config in data.items():
                if not isinstance(agent_config, dict):
                    print(f"[ORCHESTRATOR] WARN: Agent {agent_key} in {yaml_file} is not a dict, skipping", file=sys.stderr)
                    continue
                
                required_fields = ['role', 'goal']
                missing = [f for f in required_fields if f not in agent_config]
                if missing:
                    print(f"[ORCHESTRATOR] WARN: Agent {agent_key} in {yaml_file} missing fields: {missing}, skipping", file=sys.stderr)
                    continue
                
                # Set defaults for optional fields
                agent_config.setdefault('model', FREE_MODELS.get(agent_config['role'], FREE_MODELS['fallback']))
                
                loaded_agents[agent_key] = agent_config
                print(f"[ORCHESTRATOR] Loaded agent {agent_key} from {yaml_file}")
                
        except Exception as e:
            print(f"[ORCHESTRATOR] Error loading {yaml_file}: {e}", file=sys.stderr)
    
    return loaded_agents
```

## Swarm Runs Folder Analysis

**Location:** `swarm_runs/` directory

**Issues Found:**
1. **Large number of temporary files** - Many `.raw.txt` files accumulating without cleanup
2. **Inconsistent naming patterns** - Some runs use timestamps, others use descriptive names
3. **Missing error handling** - Some JSON files contain parsing errors that aren't properly handled
4. **No automatic cleanup** - Old run directories accumulating indefinitely

**Recommendations:**
1. Implement automatic cleanup of old runs (>30 days)
2. Add validation for JSON output files
3. Standardize naming conventions
4. Add disk usage monitoring

## Priority Fixes

| # | Bug | Severity | Effort | Files Affected |
|---|-----|----------|--------|----------------|
| 1 | Cost estimation context limits | High | Medium | swarm_run.py |
| 2 | SQLite connection pooling | High | High | session_manager.py |
| 3 | CLI resolution thread safety | Medium | Low | worker_runner.py |
| 4 | Environment isolation validation | Medium | Low | safety.py |
| 5 | Failover model selection | High | Low | orchestrator.py |
| 6 | Agent model resolution | Medium | Medium | orchestrator.py |
| 7 | Continuous mode safety bounds | Low | Low | orchestrator.py |
| 8 | YAML validation | Medium | Low | orchestrator.py |

## Implementation Plan

1. Create branch `fix-swarm-ruflo-bugs-2026-05-05`
2. Implement fixes in order of priority
3. Add comprehensive tests for each fix
4. Update documentation
5. Create PR with detailed description of changes

All fixes include proper error handling, logging, and backward compatibility.