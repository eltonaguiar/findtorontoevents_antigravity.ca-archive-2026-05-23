# MySQL Environment Setup

This document explains how to configure database credentials for the alpha engine's MySQL sync workflows.

## Credential Chain

All database scripts resolve credentials through `tools/db_env.py`. The resolution order is:

1. **New names** (recommended): `DB_PASS_STOCKS`, `DB_PASS_BACKTESTS`
2. **Common GH secret**: `MYSQL_PASSWORD`
3. **Legacy names**: `DB_STOCKS_PASSWORD`, `DB_BACKTESTS_PASSWORD`
4. **Older aliases**: `AUDIT_DB_PASS`, `DB_PASSWORD`

## GitHub Secrets (CI)

Set these in **Settings > Secrets and variables > Actions**:

| Secret | Purpose | Required |
|--------|---------|----------|
| `DB_PASS_STOCKS` | Password for `ejaguiar1_stocks` | Yes |
| `DB_PASS_BACKTESTS` | Password for `ejaguiar1_backtests` | Yes (if backtest DB exists) |
| `MYSQL_PASSWORD` | Fallback for both databases | Optional (used if specific secrets missing) |

The workflows use `${{ secrets.DB_PASS_STOCKS || secrets.MYSQL_PASSWORD }}` so either secret works.

## Local Development

### Windows (PowerShell)
```powershell
[System.Environment]::SetEnvironmentVariable("DB_PASS_STOCKS", "your_password", "User")
[System.Environment]::SetEnvironmentVariable("DB_PASS_BACKTESTS", "your_password", "User")
```

### Linux/macOS (bash)
```bash
export DB_PASS_STOCKS="your_password"
export DB_PASS_BACKTESTS="your_password"
```

### .env file (not committed)
```
DB_PASS_STOCKS=your_password
DB_PASS_BACKTESTS=your_password
```

## Validation

Run the env check script to verify your credentials are configured:

```bash
python tools/env_check.py              # check stocks DB
python tools/env_check.py --backtests  # check backtests DB
python tools/env_check.py --all        # check both
```

## Troubleshooting

### "Access denied for user"
- Verify the password is correct
- Check that the MySQL user has `INSERT`/`UPDATE` grants on the target database
- Confirm the host is `mysql.50webs.com`

### "Unknown database"
- The `ejaguiar1_backtests` database may not be provisioned yet
- Falls back to `ejaguiar1_stocks` if `DB_NAME_BACKTESTS` is not set

### Workflow silently passes but no data synced
- Old workflows used `|| echo "non-fatal"` — this was fixed in PR #1096
- Check the workflow run logs for actual error messages
