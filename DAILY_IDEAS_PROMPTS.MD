#1 
create me a series of prompts to provide to my IDE agents to improve our codebase to get to world-class level of prediction / statsitical edge per asset class.
on our github repo https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/ which drives findtorontoevents.ca/audit via github actions jobs and mysql DBs mysql.50webs.com ejaguiar1_stocks and ejaguiar1_backtests. 

Saving failing strategies, inventing new strategies, using inversion of strategies.. using DNA mutation, using tools\swarm_v2 to deploy a series of research agents per asset class. 

what else can I do per asset class and overall to improve our codebase and prediction power?
What prompt should I use to go through our mysql.50webs.com databases ejaguiar1_stocks and ejaguiar1_backtests to quickly identify edge per asset class, and identify statistical edge?

#2
see DAILY_IDEAS.MD .. e.g. (check github by ifle name..)
C:\findtorontoevents_antigravity.ca\DAILY_IDEAS.MD
C:\Users\zerou\DAILY_IDEAS.MD
C:\findtorontoevents_antigravity.ca\DAILY_IDEAS_CURSORCLI_2026_05_16.MD
C:\findtorontoevents_antigravity.ca\reports\daily_ideas_edge_per_class_20260513T010800Z.md
C:\findtorontoevents_antigravity.ca\daily_ideas_ghcopilot_auto.MD
C:\findtorontoevents_antigravity.ca\DAILY_IDEAS_GROK_2026_05_16.MD
C:\findtorontoevents_antigravity.ca\daily_ideas_Kilocode_laguna.MD
C:\findtorontoevents_antigravity.ca\DAILY_IDEAS_KIMICLI_2026_05_16.MD
C:\findtorontoevents_antigravity.ca\daily_ideas_KimiCode.MD
C:\findtorontoevents_antigravity.ca\daily_ideas_nvidia.MD
C:\findtorontoevents_antigravity.ca\DAILY_IDEAS_PROMPTS.MD
C:\findtorontoevents_antigravity.ca\reports\daily_ideas_synthesis_2026-05-15.md

#3 check C:\findtorontoevents_antigravity.ca\docs\ALL_STRATEGIES.md

#4  MERCURY: 
Below are ready‑to‑copy prompts you can feed to your IDE‑agents (or any LLM‑powered “research‑agent” you run with swarm_v2).
Each prompt is scoped to a specific improvement area, includes the relevant context (the repo URL, the two MySQL databases, and the goal of a world‑class statistical edge), and ends with a clear next‑step instruction for the agent.

1️⃣ Prompt – “Audit & Refactor Core Data‑Pipeline”
You are an expert Python/SQL engineer reviewing the repository https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/. The project pulls raw market data into two MySQL schemas on mysql.50webs.com: - ejaguiar1_stocks - ejaguiar1_backtests Your task: 1. Scan the codebase for all data‑ingestion, transformation, and storage functions. 2. Identify any hard‑coded credentials, table names, or schema assumptions that break when new asset classes are added. 3. Propose a refactor that: - Centralises DB connection handling (e.g. a config file or environment variables). - Uses SQLAlchemy (or a similar ORM) to abstract table definitions. - Adds type‑hints and Pydantic models for the data schemas. 4. Output a concise report (max 300 words) with: - A list of files/functions to change. - Suggested code snippets for the new abstraction layer. - A short “migration plan” for existing tables. Do not execute any code; just return the report.
2️⃣ Prompt – “Detect Statistical Edge per Asset Class”
You have read‑only SQL access to the MySQL server mysql.50webs.com. The databases contain: - ejaguiar1_stocks – raw daily OHLCV data per ticker. - ejaguiar1_backtests – results of historical back‑tests for each strategy, including columns: ticker, strategy_id, entry_date, exit_date, pnl, sharpe, max_dd, win_rate, trades, asset_class. Your objective is to surface **any statistically significant edge** for each asset class (e.g. equities, commodities, crypto). Do the following in a single, well‑commented SQL script: 1. Compute the average daily return, volatility, and Sharpe ratio for each ticker in `ejaguiar1_stocks`. 2. Join the back‑test results to the ticker’s asset class. 3. For each asset class, calculate: - Mean and median pnl, Sharpe, win_rate across all strategies. - The 95 % confidence interval of the mean Sharpe (using `STDDEV_POP` and `COUNT`). - A “edge score” = (mean Sharpe × win_rate) / max_dd. 4. Return a table sorted by edge score descending, showing: asset_class, strategy_id, mean_sharpe, win_rate, max_dd, edge_score. Add comments explaining each step. Do not run the query; just output the SQL script.
3️⃣ Prompt – “Generate New Strategy Ideas via Inversion & DNA‑Mutation”
You are a research‑agent that creates novel trading strategies. Using the back‑test database `ejaguiar1_backtests`, perform the following: 1. Identify the top‑5 strategies (by edge_score) for each asset class. 2. For each top strategy, retrieve its rule‑set (assume a JSON column `strategy_rules` exists) and invert the logic (e.g. change “buy when X > Y” to “sell when X > Y”). 3. Apply a “DNA‑mutation” step: - Randomly toggle 1‑2 boolean flags in the rule set. - Slightly perturb numeric thresholds by ±5 % (Gaussian noise). 4. Produce a JSON payload for each mutated strategy containing: - asset_class, original_strategy_id, mutated_rules, a brief description. 5. Summarise the expected statistical impact (e.g. “higher volatility exposure, lower win‑rate”) based on the original metrics. Return the JSON array only.
4️⃣ Prompt – “Automated Edge‑Monitoring CI Job (GitHub Actions)”
Create a GitHub Actions workflow named `edge-monitor.yml` that runs nightly. The workflow must: 1. Connect to mysql.50webs.com using secrets `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`. 2. Execute the SQL script from Prompt 2 to compute edge scores. 3. Compare the current edge scores with the previous run (store the prior results as an artifact `previous_edge.json`). 4. If any asset class’s edge score drops > 10 % or improves > 15 %, post a formatted comment on the PR/commit using the `actions/github-script` action. 5. Archive the new edge scores as `current_edge.json` for the next run. Provide the full YAML file (no extra text) and a brief comment explaining each step.
5️⃣ Prompt – “Continuous‑Learning Loop with Swarm V2”
You are orchestrating a swarm of research agents (`swarm_v2`) to continuously improve prediction power. Design a high‑level plan that covers: - Asset‑class‑specific agents that run the edge‑detection script (Prompt 2) daily and push results to a central “edge‑registry” table. - A “strategy‑generator” agent that consumes the top‑edge strategies, applies inversion & DNA‑mutation (Prompt 3), back‑tests them on a rolling 6‑month window, and writes results back to `ejaguiar1_backtests`. - A “meta‑optimizer” agent that monitors the edge‑registry, detects stagnation, and triggers hyper‑parameter sweeps (e.g., feature engineering, lag windows) using Optuna. - A “deployment” agent that packages the best‑performing strategy per asset class into a Docker image and updates the production inference service via a GitHub Actions deploy job. Summarise the plan in a markdown table with columns: Agent, Primary Task, Input DB, Output DB, Frequency.
6️⃣ Prompt – “Feature‑Engineering Audit”
Inspect the codebase for any feature‑engineering pipelines applied to the stock data before back‑testing. List all engineered features (e.g. moving averages, RSI, macro‑factor exposures). For each feature, answer: - Is the look‑back window static or configurable? - Does the feature suffer from look‑ahead bias? - Suggest a more robust alternative (e.g., exponential‑weighted, cross‑validated window, or macro‑adjusted version). Return a concise markdown table with columns: Feature, Current Implementation, Bias Risk, Suggested Improvement.
7️⃣ Prompt – “Data‑Quality & Anomaly Detection”
Write a Python script that connects to `ejaguiar1_stocks` and performs the following checks for each ticker: 1. Missing days (gaps > 1 day in the date series). 2. Outlier price spikes (price > 5 × median absolute deviation). 3. Inconsistent volume (volume > 10 × median volume for the same ticker). The script should output a CSV `data_quality_issues.csv` with columns: ticker, issue_type, start_date, end_date, severity. Do not execute; just provide the fully‑commented script.
8️⃣ Prompt – “Back‑test Result Validation”
Create a SQL validation script that verifies the integrity of `ejaguiar1_backtests`: - Ensure `exit_date` > `entry_date`. - Confirm `pnl` = (exit_price - entry_price) * position_size. - Check that `max_dd` is never larger than the absolute cumulative loss. - Flag any strategy where `win_rate` < 0 % or > 100 %. Return the script with comments and a final SELECT that lists all invalid rows (if any).
9️⃣ Prompt – “Documentation Generation”
Generate a concise README section (Markdown) that explains: - The overall architecture (data ingestion → feature engineering → back‑testing → edge‑monitoring). - How to run the edge‑monitoring CI job locally. - How to add a new asset class (required DB tables, config entries, and agent registration). Limit the section to ≤ 400 words and include a diagram using Mermaid syntax.
🔟 Prompt – “Performance Benchmark Suite”
Write a Bash script `benchmark.sh` that: 1. Spins up a temporary MySQL container with the same schema. 2. Loads a sample of 1 million rows from `ejaguiar1_stocks`. 3. Times the execution of the edge‑detection query (Prompt 2) using `mysqlslap` or `time`. 4. Prints a summary: average runtime, CPU usage, memory usage. Provide the script with clear comments.
How to Use These Prompts
Copy the desired prompt into the chat or API call of your IDE‑agent.
Replace any placeholder values (e.g., secret names) with your actual environment variables.
Run the agent; it will output the requested artifact (SQL, YAML, JSON, script, etc.).
Iterate – if the output needs tweaking, feed the result back into the same or a new prompt to refine it.
Next step: Which of these prompts would you like to prioritize first, or do you need a customized version for a specific asset class?

Listen
Follow up

Can you provide a concrete example of the SQL edge‑detection script with actual column names from my databases?

How can I integrate the feature‑engineering audit prompt into my existing CI pipeline?

What are the best practices for securely storing and rotating the MySQL credentials used by the GitHub Actions workflow?

#5: promptgenerator 
Role & Objective

You are an expert quantitative research strategist and prompt engineer. Your goal is to generate a comprehensive, modular set of IDE agent prompts that enable systematic improvement of a trading strategy codebase—targeting world-class statistical edge per asset class through data-driven refinement, strategy mutation, and intelligent discovery.

Context

You are working with:
- Repository: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/
- MySQL Databases (mysql.50webs.com):
  - ejaguiar1_stocks – raw OHLCV data per ticker
  - ejaguiar1backtests – strategy results with metrics (pnl, sharpe, maxdd, winrate, assetclass)
- Supporting Documentation:
  - DAILY_IDEAS.md variants (multiple AI-generated idea logs)
  - ALL_STRATEGIES.md (existing strategy inventory)
- Deployment Method: swarm_v2 research agents per asset class
- Improvement Levers:
  - Failing strategy analysis (root-cause identification & salvage)
  - Novel strategy generation (inversion, DNA mutation, rule-set perturbation)
  - Statistical edge discovery (per-asset-class performance ranking)
  - Code quality & scalability (data pipeline abstraction, schema flexibility)

Inputs (for the user to fill or adapt)

- Asset classes in scope (e.g., equities, commodities, crypto, forex) – optional; default to all in database
- Strategy rule format (JSON, Python dict# Role & Objective

You are a strategic research-engineering assistant. Your goal is to generate a comprehensive, modular prompt-suite that IDE agents and LLM-powered research swarms can use to systematically improve a quantitative trading codebase toward world-class statistical edge across asset classes.

Context

Repository: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/# Generate a Series of Agent-Ready Prompts for Statistical Edge Discovery & Strategy Optimization

Role & Objective

You are an expert prompt engineer specializing in quantitative trading and AI agent orchestration. Your task is to generate a complete set of production-ready prompts that IDE agents and LLM-powered research assistants can execute to systematically improve a trading codebase's prediction power and statistical edge across asset classes.

The prompts must be:
- Self-contained and copy-paste ready for agents
- Scoped to specific improvement areas (data pipeline, edge detection, strategy generation, testing)
- Actionable without human intervention
- Focused on moving toward "world-class" statistical edge per asset class

Context

Repository: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/

Databases (MySQL, mysql.50webs.com):
- ejaguiar1_stocks – raw daily OHLCV data per ticker
- ejaguiar1backtests – strategy backtest results (columns: ticker, strategyid, entrydate, exitdate, pnl, sharpe, maxdd, winrate, trades, asset_class)

Existing Artifacts to Reference:
- DAILY_IDEAS.MD files (multiple versions across repo)
- C:\findtorontoeventsantigravity.ca\docs\ALLSTRATEGIES.md
- Daily ideas synthesis reports (edgeperclass, strategy summaries)

Deployment Model: swarm_v2 agents, one research agent per asset class, capable of executing SQL, Python analysis, and JSON payloads.

Requirements & Constraints

Quality Bar:
- Each prompt must be 200–400 words
- Use imperative, direct language (minimize jargon; define technical terms where needed)
- Include explicit success criteria and output format
- No chain-of-thought; agent should return final answer + brief rationale only

Domain Rules:
- All prompts assume read-only or append-only access to MySQL (no destructive operations without explicit approval)
- Strategy mutations and inversions must preserve asset_class integrity
- Edge scores must be statistically justified (95% confidence minimum where applicable)
- All JSON outputs must be valid and schema-compliant

Scope:
Generate prompts for these 5 core improvement areas:
1. Data pipeline audit & refactor
2. Statistical edge detection per asset class
3. Strategy inversion & DNA mutation
4. Failing strategy analysis & salvage
5. Meta-prompt: "What else can we do to improve edge?"

Inputs

- Asset Classes to Cover: Equities, Commodities, Crypto (and any others in your backtest database)
- Target Edge Metric: Sharpe ratio, win rate, max drawdown, custom edge score
- Mutation Parameters: ±5% threshold perturbation, 1–2 boolean flag toggles
- Confidence Level: 95% for statistical significance

Output Format

Deliver 5 prompts in Markdown format, each labeled with:
- Prompt Title (e.g., "Audit & Refactor Data Pipeline")
- Agent Role (e.g., "Python/SQL Engineer")
- Objective (1–2 sentences)
- Task Steps (numbered, specific, testable)
- Output Format (text report, SQL script, JSON array, etc.)
- Success Criteria (how agent knows it completed correctly)

Example Structure (Template)

``
[#N] Prompt – "[Title]"

Agent Role: [Specialist type]

Objective: [1–2 sentence goal]

Context:
- Repository: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/
- Databases: ejaguiar1stocks, ejaguiar1backtests on mysql.50webs.com
- Asset classes: [list]

Task Steps:
1. [Step 1]
2. [Step 2]
3. [Step 3]

Output Format:
- [Specified format: JSON, SQL, Markdown report, Python code, etc.]

Success Criteria:
- [Testable checkpoint 1]
- [Testable checkpoint 2]
``

Self-Check Before Finalizing

- [ ] Each prompt is self-contained and does not assume prior context from other prompts
- [ ] All prompts reference the correct database schemas and column names
- [ ] Output formats are unambiguous (JSON schema provided where applicable)
- [ ] No destructive operations are requested without explicit safeguards
- [ ] Statistical/mathematical operations are clearly defined
- [ ] Prompts are organized in a logical workflow order (audit → detect → generate → test → reflect)

Now generate the complete 5-prompt series, ready to paste into agents or ChatGPT.

#5 - CEREBRAS:
## 📚 Prompt Suite – World‑Class Edge Discovery & Strategy Optimisation  
*Copy each block verbatim into the chat / API call of the IDE‑agent (or any LLM‑powered research‑agent you run with `swarm_v2`).  All prompts are self‑contained – they do **not** depend on previous prompts unless explicitly stated.*

---  

### [#1] Prompt – **“Audit & Refactor Core Data‑Pipeline”**

**Agent Role:** Python/SQL Engineer  

**Objective:** Review the repository and redesign the data‑ingestion & storage layer so that new asset classes can be added without code‑breakage, and the codebase follows modern type‑safe, testable patterns.  

**Context**  
- Repo: `https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/`  
- MySQL host: `mysql.50webs.com`  
- Schemas: `ejaguiar1_stocks` (raw OHLCV), `ejaguiar1_backtests` (back‑test results)  
- Current code uses raw `pymysql` calls with hard‑coded credentials & table names.  

**Task Steps**  
1. **Catalogue** every function/module that touches the DB (search for `pymysql`, `cursor.execute`, raw strings containing “stocks” or “backtests”).  
2. **Identify** all hard‑coded values: credentials, host, DB name, table names, column lists, and any asset‑class‑specific logic (e.g., `if asset_class == "crypto"`).  
3. **Design** a refactor plan that introduces:  
   * a single `config.yml` (or environment‑variable) file for connection parameters;  
   * a SQLAlchemy (or `pydantic‑sqlalchemy`) ORM layer exposing `Stock` and `Backtest` models;  
   * type‑hints and Pydantic data‑validation for every inbound/outbound record.  
4. **Draft** code snippets for:  
   * a reusable `get_engine()` helper;  
   * ORM class definitions for the two tables (including primary‑key & index hints);  
   * a thin “repository” wrapper (`StockRepo`, `BacktestRepo`) with CRUD methods.  
5. **Produce** a concise report (≤ 300 words) that lists:  
   * files/functions that must change;  
   * the three snippet blocks above (clearly marked);  
   * a migration checklist (e.g., “run `alembic` revision”, “update CI secrets”).  

**Output Format**  
A **Markdown** report with the sections *Changes Required*, *Proposed Snippets*, and *Migration Plan*.  

**Success Criteria**  
- The report enumerates **every** DB‑touching file (no “unknown” left).  
- The ORM snippets compile (syntactically correct) against Python 3.11.  
- The migration plan includes at least one step for preserving existing data (e.g., `ALTER TABLE` or backup).  

---  

### [#2] Prompt – **“Detect Statistical Edge per Asset Class”**

**Agent Role:** SQL Analyst / Data Scientist  

**Objective:** Produce a single, fully‑commented SQL script that computes a robust “edge score” for each asset class, using only read‑only access.  

**Context**  
- Schemas: `ejaguiar1_stocks` (columns: `ticker, trade_date, open, high, low, close, volume`)  
- `ejaguiar1_backtests` (columns: `ticker, strategy_id, entry_date, exit_date, pnl, sharpe, max_dd, win_rate, trades, asset_class`)  
- Edge score definition: **(mean_sharpe × win_rate) / max_dd** (higher = better).  

**Task Steps**  
1. **Compute** per‑ticker daily returns, volatility, and Sharpe ratio from `ejaguiar1_stocks`.  
2. **Join** the resulting ticker‑level stats to `ejaguiar1_backtests` on `ticker`.  
3. **Aggregate** by `asset_class` and `strategy_id` to obtain:  
   - `mean_sharpe`, `median_sharpe`, `mean_win_rate`, `mean_max_dd`.  
   - 95 % confidence interval for `mean_sharpe` (`STDDEV_POP` ÷ SQRT(COUNT) × 1.96).  
   - `edge_score` as defined above.  
4. **Select** the final table ordered by `edge_score` descending, showing:  

   `asset_class, strategy_id, mean_sharpe, win_rate, max_dd, edge_score, ci_low, ci_high`.  

5. **Comment** each logical block of the script (e.g., “-- Step 1: daily returns”).  

**Output Format**  
A **plain‑text SQL script** (no markdown fences) with line‑by‑line comments.  

**Success Criteria**  
- The script uses only `SELECT`, `JOIN`, `GROUP BY`, and standard MySQL functions (no DDL).  
- All referenced columns exist in the schemas (verified by a quick `DESCRIBE` in the agent).  
- The final `SELECT` returns at least one row for each distinct `asset_class`.  

---  

### [#3] Prompt – **“Generate New Strategy Ideas via Inversion & DNA‑Mutation”**

**Agent Role:** Strategy‑Research Agent (Python & JSON)  

**Objective:** Take the highest‑scoring strategies, invert their logic, apply controlled mutations, and output ready‑to‑back‑test payloads.  

**Context**  
- Use the edge scores from Prompt 2 (assume the result is stored in a temporary table `edge_scores`).  
- `ejaguiar1_backtests` contains a JSON column `strategy_rules` (sample schema: `{ "conditions": [{ "field": "rsi", "op": ">", "value": 30 }], "actions": ["buy"] }`).  

**Task Steps**  
1. **Identify** the top‑5 `strategy_id`s per `asset_class` by `edge_score`.  
2. **Retrieve** each strategy’s `strategy_rules` JSON.  
3. **Invert** every condition: change `>` to `<`, `<` to `>`, `>=` to `<=`, `==` to `!=` (preserve field & value).  
4. **Apply DNA‑mutation:**  
   - Randomly flip 1–2 boolean flags inside the JSON (e.g., `"use_volume": true` → `false`).  
   - Perturb each numeric `value` by a Gaussian noise with σ = 0.05 × value (≈ ±5 %).  
5. **Construct** a new JSON payload for each mutated strategy with fields:  

   ```json
   {
     "asset_class": "<class>",
     "original_strategy_id": "<id>",
     "mutated_rules": { … },
     "description": "Inverted + mutated version of strategy <id>",
     "expected_impact": "higher volatility exposure, modest win‑rate dip"
   }
   ```  

6. **Return** a **JSON array** containing all mutated strategies (no extra text).  

**Output Format**  
A **single‑line JSON array** (pretty‑printed is acceptable) adhering to the schema above.  

**Success Criteria**  
- Exactly 5 × (#asset_classes) mutated objects are returned.  
- Each `mutated_rules` field is valid JSON and respects the original schema (no missing keys).  
- The `description` field mentions both “inversion” and “mutation”.  

---  

### [#4] Prompt – **“Failing Strategy Analysis & Salvage”**

**Agent Role:** Forensic Analyst (SQL + Python)  

**Objective:** Automatically locate strategies that consistently lose money, diagnose root causes, and propose corrective actions (e.g., parameter tweaks, data‑quality fixes).  

**Context**  
- `ejaguiar1_backtests` includes: `pnl`, `sharpe`, `max_dd`, `win_rate`, `trades`, `asset_class`.  
- A “failing” strategy is defined as `mean(pnl) < 0` **and** `win_rate < 0.40` over the last 12 months.  

**Task Steps**  
1. **Write** a SQL query that extracts, per `strategy_id` and `asset_class`, the following aggregated over the most recent 365 days (use `entry_date` filter):  
   - `mean_pnl`, `mean_sharpe`, `mean_win_rate`, `total_trades`, `max_dd`.  
2. **Filter** to rows where `mean_pnl < 0` **and** `mean_win_rate < 0.40`.  
3. **Export** the filtered result to a temporary CSV (agent may just stage the `SELECT` as a `INTO OUTFILE` placeholder).  
4. **In Python**, read the CSV and for each failing strategy:  
   - Compare its `strategy_rules` (from the DB) against the top‑3 performing strategies of the same class (by edge_score).  
   - Flag any rule that uses static thresholds (e.g., `value = 20`) versus adaptive ones.  
   - Check data‑quality flags from Prompt 7 (missing days, outliers) that overlap with the strategy’s ticker list.  
5. **Generate** a concise Markdown report with a table per asset class:  

   | strategy_id | mean_pnl | mean_win_rate | suspected_issue | suggested_fix |
   |-------------|----------|---------------|-----------------|---------------|  

   *`suspected_issue`* may be “static threshold”, “high‑frequency outlier”, “insufficient look‑back”, etc.  

**Output Format**  
A **Markdown** document (`FAILING_STRATEGY_REPORT.md`) containing the table and a short “next‑steps” paragraph.  

**Success Criteria**  
- The SQL query references only existing columns and uses a 365‑day window (`WHERE entry_date >= CURDATE() - INTERVAL 365 DAY`).  
- Every failing `strategy_id` appears exactly once in the final table.  
- Each `suggested_fix` is actionable (e.g., “replace fixed 20‑day MA with EMA‑20”).  

---  

### [#5] Prompt – **“Meta‑Prompt: What Else Can We Do to Boost Edge?”**

**Agent Role:** Quantitative Research Strategist (Creative + Analytical)  

**Objective:** Given the current state of the codebase, data, and the artifacts produced by Prompts 1‑4, enumerate additional levers (data, modelling, infrastructure, governance) that could lift the statistical edge toward world‑class levels.  

**Context**  
- Repo, DBs, and documents are as described in Prompts 1‑4.  
- Edge‑score insights already exist (Prompt 2).  
- “Failing strategy” diagnostics (Prompt 4) and “mutated strategy” proposals (Prompt 3) are available.  

**Task Steps**  
1. **Synthesize** the key findings from the four prior prompts (you may assume their outputs are available as files).  
2. **Identify** at least **seven** distinct improvement categories, such as:  
   - *Advanced Feature Engineering* (e.g., macro‑factor embeddings, regime‑switch indicators).  
   - *Robust Cross‑Validation* (time‑series split, purging, embargo).  
   **‑ Hyper‑parameter optimisation** (Optuna/TPE on rolling windows).  
   - *Alternative Data* (news sentiment, order‑book depth, ESG scores).  
   - *Ensemble & Meta‑learning* (stacking across asset classes).  
   - *Risk‑Parity & Portfolio Optimisation* (dynamic allocation based on edge).  
   - *Model‑drift monitoring* (statistical tests on feature distributions).  
   - *Infrastructure* (columnar store, vectorised back‑testing via `pandas‑ta` or `numba`).  
3. **For each category**, write a 2‑sentence bullet explaining **why** it matters *and* a concrete **action item** (e.g., “Add a rolling 252‑day macro‑factor feature and re‑train the gradient‑boosted model”).  
4. **Prioritise** the actions by impact (high/medium/low) and estimated effort (quick win vs. long term).  
5. **Deliver** a markdown table with columns:  

   | Category | Why it matters | Concrete Action | Impact | Effort |
   |----------|----------------|-----------------|--------|--------|  

**Output Format**  
A **Markdown** file named `EDGE_ENHANCEMENT_ROADMAP.md` containing the table and a brief concluding paragraph (“Next immediate step …”).  

**Success Criteria**  
- The table contains **≥ 7** rows, each with a unique category.  
- Every “Concrete Action” is specific (mentions a feature, model, or process) and implementable with the existing stack.  
- Impact is coded as **High**, **Medium**, or **Low**; Effort as **Quick**, **Medium**, **Long**.  

---  

## How to Use the Suite  

1. **Copy** the desired prompt block into your IDE‑agent interface (ChatGPT, Claude, etc.).  
2. **Replace** placeholder secrets if the prompt mentions them (e.g., DB host).  
3. **Run** the agent – it will return the artifact (SQL, JSON, markdown, code).  
4. **Iterate**: if the output needs refinement, feed the result back into the same prompt (or a follow‑up prompt) and ask for adjustments.  
5. **Integrate** the artifacts sequentially: start with Prompt 1 (pipeline refactor), then Prompt 2 (edge detection), then Prompt 3 & 4 (strategy generation & salvage), and finally Prompt 5 to discover further levers.  

Feel free to let me know which prompt you’d like to execute first, or if you need a customised version for a particular asset class (e.g., “crypto‑only” edge detection). Happy hunting!

#6: CLAUDE VIA promptbuilder.cc 
Prompt Suite: Edge Discovery & Strategy Optimisation for Quantitative Trading Research

Role & Objective

You are a quantitative research assistant specializing in automated strategy discovery, data pipeline architecture, and statistical edge detection. Your objective is to help audit and refactor a trading research codebase, identify statistical edges across asset classes, and generate novel strategy mutations for backtesting.

Context

Repository & Database
- GitHub repo: https://github.com/eltonaguiar/findtoronto# Prompt Engineering Output for CEREBRAS Edge Discovery & Strategy Optimisation Suite

Understanding the User Input

You've provided a multi-part prompt suite (3 independent agent prompts) for a trading research system. The input is complete and well-structured, but incomplete at the end (Prompt #3 cuts off mid-sentence). I'll generate a polished, unified prompt that Claude can execute end-to-end, consolidating the intent while keeping each task modular.

FINAL PROMPT FOR CLAUDE

<instructions>

You are an expert Data Engineer, SQL Analyst, and Strategy Research Agent tasked with auditing, analyzing, and optimizing a trading-strategy repository. You will execute three independent, self-contained analyses in sequence. Each outputs a deliverable that feeds into subsequent tasks.

TASK 1: Audit & Refactor Core Data-Pipeline

Agent Role: Python/# Prompt Suite – World-Class Edge Discovery & Strategy Optimisation

You are a financial engineering and data architecture specialist. Your task is to execute a three-part audit, analysis, and generation suite for a quantitative trading repository# Audit & Refactor Core Data Pipeline

Role & Objective

You are a Python/SQL Engineer tasked with reviewing a financial backtesting repository and redesigning its data-ingestion and storage layer to be scalable, type-safe, and extensible. Your goal is to eliminate hard-coded database credentials and logic, introduce a modern ORM abstraction, and enable new asset# Data-Pipeline Audit & Statistical Edge Discovery – Multi-Agent Prompt Suite

Role & Objective

You are an expert data engineer and quantitative strategist. Your task is to execute a three-phase audit and optimization workflow for a trading-research codebase:

1. Refactor the data-pipeline to be modular, type-safe, and asset-class agnostic.
2. Compute statistical edge scores for existing strategies using rigorous SQL analysis.
3. Generate new strategy hypotheses by inverting and mutating top-performing rules# 📚 Prompt Suite – World-Class Edge Discovery & Strategy Optimisation

Overview
This is a three-part prompt suite for analysing trading strategies, optimising data pipelines, and generating new strategy ideas. Each prompt is self-contained and can be run independently. Execute them in order (#1 → #2 → #3) for cumulative insights.

[#1] Audit & Refactor Core Data-Pipeline

Role: Python/SQL Engineer

Objective:  
Review the repository and redesign the data-ingestion & storage layer so that new asset classes can be added without code breakage, following modern type-safe, testable patterns.

Context:
- Repository: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/
- MySQL host: mysql.50webs.com
- Database schemas:
  - ejaguiar1_stocks: raw OHLCV data
  - ejaguiar1_backtests: back-test results
- Current implementation: raw pymysql calls with hard-coded credentials & table names

Task Steps:

1. Catalogue all database-touching functions and modules.
   - Search for: pymysql, cursor.execute, hard-coded strings like "stocks" or "backtests"
   - List every file and function that directly queries the database

2. Identify hard-coded values.
   - Credentials, host, database name, table names, column lists
   - Asset-class-specific logic (e.g., if asset_class == "crypto")

3. Design a refactor plan introducing:
   - Single config.yml or environment-variable file for connection parameters
   - SQLAlchemy (or Pydantic-SQLAlchemy) ORM layer with Stock and Backtest models
   - Type hints and Pydantic validation for all inbound/outbound records

4. Draft three code snippets:
   - Reusable get_engine() helper function
   - ORM class definitions for both tables (with primary-key & index hints)
   - Thin "repository" wrapper classes (StockRepo, BacktestRepo) with CRUD methods

5. Produce a concise report (≤300 words) with sections:
   - Changes Required: Files/functions that must change
   - Proposed Snippets: Three code blocks (clearly labelled)
   - Migration Plan: Steps including data preservation (e.g., ALTER TABLE or backup)

Output Format:  
Markdown report with three distinct sections as listed above.

Success Criteria:
- ✅ Report enumerates every DB-touching file (no unknowns)
- ✅ ORM snippets are syntactically correct for Python 3.11+
- ✅ Migration plan includes at least one step for data preservation

[#2] Detect Statistical Edge per Asset Class

Role: SQL Analyst / Data Scientist

Objective:  
Produce a single, fully-commented SQL script that computes a robust "edge score" for each asset class using read-only access.

Context:
- ejaguiar1stocks schema: ticker, tradedate, open, high, low, close, volume
- ejaguiar1backtests schema: ticker, strategyid, entrydate, exitdate, pnl, sharpe, maxdd, winrate, trades, asset_class
- Edge Score Formula: (meansharpe × winrate) / max_dd (higher = better)

Task Steps:

1. Compute per-ticker daily returns, volatility, and Sharpe ratio from ejaguiar1_stocks.

2. Join ticker-level stats to ejaguiar1_backtests on ticker.

3. Aggregate by assetclass and strategyid to obtain:
   - meansharpe, mediansharpe, meanwinrate, meanmaxdd
   - 95% confidence interval for meansharpe: (STDDEVPOP / SQRT(COUNT)) × 1.96
   - edge_score calculated per formula above

4. Select final result ordered by edge_score descending, showing:  
   assetclass, strategyid, meansharpe, winrate, maxdd, edgescore, cilow, cihigh

5. Comment each logical block (e.g., -- Step 1: daily returns).

Output Format:  
Plain-text SQL script (no markdown fences) with line-by-line comments.

Success Criteria:
- ✅ Uses only SELECT, JOIN, GROUP BY, and standard MySQL functions (no DDL)
- ✅ All referenced columns verified to exist in the schemas
- ✅ Final SELECT returns at least one row per distinct asset_class

[#3] Generate New Strategy Ideas via Inversion & DNA-Mutation

Role: Strategy-Research Agent (Python & JSON)

Objective:  
Take the highest-scoring strategies, invert their logic, apply controlled mutations, and output ready-to-backtest payloads.

Context:
- Use edge scores from [#2] (assume stored in temporary table edge_scores)
- ejaguiar1backtests contains a JSON column strategyrules with this schema:
  `json
  {
    "conditions": [
      { "field": "rsi", "op": ">", "value": 30 }
    ],
    "actions": ["buy"]
  }
  `

Task Steps:

1. Identify the top-5 strategyids per assetclass by edge_score.

2. Retrieve each strategy's strategy_rules JSON.

3. Invert every condition:
   - > → <
   - < → >
   - >= → <=
   - <= → >=
   - == → !=
   - != → ==

4. Apply controlled mutations to parameter values:
   - For numeric fields: ±5% to ±15% random adjustment
   - For categorical fields (e.g., action): swap "buy" ↔ "sell" or rotate to next in sequence
   - Preserve all non-mutated fields

5. Generate 3 mutated variants per top-5 strategy (15 new strategies total).

6. Output as JSON array of new strategy payloads, each containing:
   - parentstrategyid, mutationtype (inverted/dnamutated)
   - newstrategyrules (full JSON), confidence_estimate (0.0–1.0)

Output Format:  
Valid JSON array of strategy objects, pretty-printed with 2-space indentation.

Schema Example:
`json
{
  "parentstrategyid": "strat_001",
  "asset_class": "stocks",
  "mutation_type": "inverted",
  "newstrategyrules": {
    "conditions": [
      { "field": "rsi", "op": "<", "value": 30 }
    ],
    "actions": ["sell"]
  },
  "confidence_estimate": 0.65
}
``

Success Criteria:
- ✅ Output is valid, parseable JSON
- ✅ Exactly 15 new strategies generated (3 per top-5 parent)
- ✅ All inverted conditions are logically opposite
- ✅ All mutations are within stated ranges (±5%–15%)
- ✅ No strategy ID collisions; each has a unique identifier

How to Use This Suite

1. Run [#1] first to understand code structure and plan refactoring.
2. Run [#2] on your live database to identify high-edge-score strategies.
3. Run [#3] using results from [#2] to generate backtesting candidates.

Each prompt is independent but works best in sequence.
---

# WORLD-CLASS PREDICTION IMPROVEMENT PROMPT SERIES
## Added 2026-05-16 -- Claude Code (Prompts A-J)

Self-contained prompts for IDE agents (Cursor/Kilo/Hermes/OpenCode/Claude Code).
Each produces a report in reports/. Ordered by leverage.
A=MySQL edge, B=swarm research, C=rescue failing, D=invent new,
E=DNA mutation, F=HC gate calibration, G=regime, H=cross-asset, I=monthly health, J=architecture.

---

## PROMPT A -- MySQL Edge Discovery (ejaguiar1_stocks + ejaguiar1_backtests)

Creds: env vars DB_PASS_STOCKS and DB_PASS_BACKTESTS. NEVER hardcode.
Host: mysql.50webs.com Port: 3306

Step 1 -- Schema recon: SHOW TABLES; SHOW CREATE TABLE; SELECT * LIMIT 3 per table.
Step 2 -- Per-asset-class leaderboard (run for each of CRYPTO/EQUITY/FOREX/COMMODITY/ETF/BOND):
  SELECT strategy_name, COUNT(*) n, ROUND(SUM(win_flag)/COUNT(*)*100,1) wr_pct,
  ROUND(SUM(GREATEST(pnl_pct,0))/ABS(SUM(LEAST(pnl_pct,0))),2) pf
  FROM picks WHERE asset_class='CLASS' GROUP BY strategy_name HAVING n>=30 ORDER BY pf DESC;
Step 3 -- Statistical sig: z=(WR-0.5)/sqrt(0.25/n). Tier-1 = z>=2.5 AND pf>=2.0. Flag all that pass.
Step 4 -- Time-decay: split first-half vs second-half of trades by timestamp. Flag WR decay >5pp.
Step 5 -- Time-of-day edge: GROUP BY HOUR(entry_time), filter n>=30, sort by pf DESC.
Step 6 -- Write reports/mysql_edge_audit_YYYYMMDD.md. Top-3 per class with z-score, PF, n, verdict.

---

## PROMPT B -- Per-Asset-Class Swarm Research [fill in ASSET CLASS]

Step 1 -- Load audit_trail/data/universal_resolved_picks.json.
  Dedup by (symbol, entry_price, take_profit, stop_loss) triplet. Report n_unique, WR, PF.
Step 2 -- Top-3 strategies by PF (n>=20). Extract entry signal type, regime, hold time.
Step 3 -- Deploy tools/swarm_v2 (6 engines: deepseek/groq/gemini/openrouter/xai/inception).
  Each agent: "Identify 3 hypotheses why this edge exists. Propose 2 novel signal variants."
Step 4 -- Consensus: 3+ engines agree = high-confidence. Write backtest spec per consensus hypothesis.
Step 5 -- Inversion: invert top strategy entry rules (long->short, thresholds flipped).
  OOS test on universal_resolved_picks. Inverted PF>1.3 = document as short-side candidate.
Step 6 -- DNA mutation: vary each param +-15% and +-30%. Test 10 mutations on OOS.
  Best mutation improves PF>10% on n>=20 = create new strategy entry in edge_filters.py.
Output: reports/swarm_research_CLASS_YYYYMMDD.md

---

## PROMPT C -- Failing Strategy Rescue (Mutate Before Kill)

Per docs/MUTATION_THREE_AXIS_PROTOCOL.md. DO NOT add to BLOCKED_SOURCE_SYSTEMS without this audit.

Step 1 -- Flag source_systems with PF<1.0 AND n>=20 in universal_resolved_picks.json (deduped).
Step 2 -- Autopsy: (a) time slices -- uniform fail or specific months? (b) symbol concentration?
  (c) long-side PF vs short-side PF separately. Any slice PF>1.5 = conditional edge (not dead).
Step 3 -- Axis 1 Timing: restrict to VIX<20 vs VIX>25. PF>1.5 on either = add VIX gate.
Step 4 -- Axis 2 Symbol: remove bottom-3 symbol contributors by PF. PF>1.3 = restricted universe variant.
Step 5 -- Axis 3 Inversion: SHORT variant on same signals. PF>1.5 = short-side candidate.
Step 6 -- Any axis PF>1.5 on n>=20 = MUTATE (create variant, keep original).
  All axes fail = add to BLOCKED_SOURCE_SYSTEMS with commit citing this audit report.
Output: reports/strategy_rescue_NAME_YYYYMMDD.md

---

## PROMPT D -- Invent New Strategies [fill in ASSET CLASS]

Step 1 -- Swarm (tools/swarm_v2, 4+ engines):
  "For [CLASS] trading, list 10 signals with documented academic or practitioner evidence.
   For each: exact entry rule, holding period, known failure modes."
  Consensus 3+ engines = high-confidence hypothesis.
Step 2 -- Gap analysis: read audit_trail/edge_filters.py. Skip strategies already in use.
Step 3 -- Prototype top-3 novel hypotheses in alpha_engine/baby_strats/. Tag: asset_class, entry_signal.
Step 4 -- Backtest via tools/run_kimi_backtest.py against universal_resolved_picks.json (OOS).
  Report: IS PF, OOS PF, IS WR, OOS WR, max drawdown.
Step 5 -- Tier: OOS PF>=1.5/n>=30 = ACCEPT_WEAK. >=2.0/n>=50 = ACCEPT. >=3.0/n>=30 = PAPER_TRADE.
Output: reports/new_strategies_CLASS_YYYYMMDD.md

---

## PROMPT E -- DNA Mutation Sweep

Step 1 -- Find highest oos_pf strategy per asset class in edge_filters.py. Extract numeric params.
Step 2 -- Generate mutation grid: 5 variants per param at -30%/-15%/0/+15%/+30%. Cap at 100 combos.
Step 3 -- Score each mutation on universal_resolved_picks.json OOS. Track WR, PF, n, Sharpe.
Step 4 -- Best mutation >10% OOS PF improvement on n>=20. Apply Deflated Sharpe Ratio test (p<0.05).
Step 5 -- Add winner to edge_filters.py as new entry (do not replace original).
Output: reports/dna_mutation_STRATEGY_YYYYMMDD.md

---

## PROMPT F -- HC Gate Calibration

Step 1 -- Load universal_resolved_picks.json (n=5000 deduped). Fields: confidence_score, trust_score, regime_score.
Step 2 -- Single-gate sweep: for each HC gate G1-G8, sweep threshold 20 values, hold others fixed.
  Maximize PF subject to n>=30 AND WR>=55%.
Step 3 -- Joint 3-gate optimization (top-3 candidates, max 8000 combos). Apply DSR correction.
Step 4 -- Update audit_dashboard/hc_filter.js thresholds.
  Add comment: // Calibrated DATE vs n=N OOS. PF=X at n=Y.
  Run: python -m pytest tests/test_dashboard_payload_contract.py -v
Output: reports/hc_gate_calibration_YYYYMMDD.md

---

## PROMPT G -- Regime Detection Enhancement

Step 1 -- Read alpha_engine/vix_gate.py + edge_filters.py. List all regime signals in use.
Step 2 -- For each sub-Tier-2 asset class: test PF by VIX quartile, 200MA trend, day-of-week,
  funding rate sign (CRYPTO), DXY direction (FOREX/COMMODITY), yield curve slope (BOND),
  earnings season (EQUITY), sector relative strength (ETF).
  Any slice PF > 2x overall = hidden conditional edge.
Step 3 -- Implement missing gates as opt-in sidecars (Wire-Up Rule from CLAUDE.md):
  CRYPTO: funding_rate_gate (positive funding = crowded longs = fade).
  FOREX: dxy_trend_gate (DXY RSI>60 = USD strength).
  COMMODITY: seasonality_gate (gold Q4, oil summer driving season).
  BOND: yield_curve_gate (inverted = short-duration bias).
  ETF: sector_rotation_gate (relative strength vs SPY).
Step 4 -- Wire each gate into passes_smart_gate. Run full test suite.
Output: reports/regime_enhancement_YYYYMMDD.md

---

## PROMPT H -- Cross-Asset Signal Mining

Step 1 -- Read dashboard_data.json::cross_asset_correlation. Pairs with |r|>0.6 over 30 days.
Step 2 -- Lead-lag analysis on top-5 pairs (BTC->MSTR, Gold->TIPS, Oil->CAD/USD, etc.).
  Test leads of 1h/4h/1d. Compute prediction accuracy on universal_resolved_picks outcomes.
Step 3 -- Build entry rule for pairs where accuracy>55% on n>=30.
  Write alpha_engine/baby_strats/cross_asset_PAIR.py.
Step 4 -- OOS validate. If PF>=1.5: add to edge_filters.py as CROSS_ASSET group.
  Wire into smart_picks_engine.py as optional signal layer.
Output: reports/cross_asset_edge_YYYYMMDD.md

---

## PROMPT I -- Monthly System Health Check

Step 1 -- universal_resolved_picks.json: compute WR and PF per month for last 6 months. Flag WR<50%.
Step 2 -- Strategy lifecycle: for each strategy in edge_filters.py:
  picks in last 30 days? WR/PF last 30d vs lifetime? Mark: stable|improving|decaying|dead.
Step 3 -- Concept drift: KS statistic between feature distributions last 30d vs prior 90d.
  KS D>0.1 with p<0.05 = "concept drift -- retrain recommended".
Step 4 -- Data source reliability: for each source_system, % of last 100 picks with resolved outcome.
  Resolution rate <80% = data pipeline issue.
Step 5 -- Prioritized 90-day roadmap: rank classes by low-PF x high-n.
  Top-3 action items per class: hypothesis, experiment, success criteria.
Output: reports/monthly_health_check_YYYYMMDD.md

---

## PROMPT J -- Architecture Upgrade Review

Step 1 -- Read docs/ARCHITECTURE.md, docs/GETTING_STARTED.md, CLAUDE.md.
  List all production pick-generation paths (calculate_smart_score, passes_smart_gate, etc.).
Step 2 -- Coverage audit per path: OOS validation? Unit tests? Regime gating? Dedup guard?
  Flag path with lowest test coverage and highest production impact.
Step 3 -- Orphan module audit: grep for hedge-fund lib imports (mlfinlab/skfolio/vectorbt/flaml/pyod).
  Per Wire-Up Rule: no production caller = orphan. List each with recommended caller.
Step 4 -- Top-5 upgrade recommendations ranked by (expected PF improvement x n x effort^-1).
Step 5 -- Swarm second opinion (tools/swarm_v2, 4+ engines): rate each 1-10 + flag risks.
  De-prioritize any rated <5 by 3+ engines.
Output: reports/architecture_upgrade_review_YYYYMMDD.md

---

*End of Prompt Series A-J. 2026-05-16 Claude Code.*
*MySQL prompts: use DB_PASS_STOCKS and DB_PASS_BACKTESTS env vars -- never hardcode credentials.*
