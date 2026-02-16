# MOVIESHOWS Database Automation - Deployment Checklist

**Status:** All code committed to GitHub ✅  
**Next Step:** Configure secrets and deploy to server

---

## ✅ Completed (On GitHub)

### Tools Created
- [x] `database_integrity_check.js` - Gap analyzer
- [x] `fix_database_gaps.js` - Automated gap fixer with Playwright
- [x] `enrich_metadata.js` - Full metadata enrichment
- [x] `check_streaming.js` - Streaming platform checker
- [x] `database_maintenance.php` - HTTP API for remote server

### GitHub Actions Workflows
- [x] `.github/workflows/movieshows-database-integrity.yml` - Weekly checks
- [x] `.github/workflows/movieshows-streaming-availability.yml` - Daily updates

### Documentation
- [x] `METADATA_ENRICHMENT_GUIDE.md`
- [x] `DATABASE_INTEGRITY_REPORT.md`
- [x] `REMOTE_AUTOMATION_GUIDE.md`

---

## 🔧 Required Setup (Do This Now)

### Step 1: Configure GitHub Secrets

Go to: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/settings/secrets/actions

Add these secrets:

| Secret Name | Value |
|-------------|-------|
| `DB_HOST` | `mysql.50webs.com` |
| `DB_USER` | `ejaguiar1_tvmoviestrailers` |
| `DB_PASSWORD` | Your database password |
| `DB_NAME` | `ejaguiar1_tvmoviestrailers` |
| `TMDB_API_KEY` | Get from https://www.themoviedb.org/settings/api |
| `OMDB_API_KEY` | Get from http://www.omdbapi.com/apikey.aspx |

### Step 2: Deploy PHP API to Your Server

**Upload via FTP:**
```
Local:  MOVIESHOWS/api/database_maintenance.php
Server: /public_html/MOVIESHOWS/api/database_maintenance.php
```

**Edit the file on server** to set your keys:
```php
$VALID_KEY = 'your_secure_random_key_here';
$TMDB_API_KEY = 'your_actual_tmdb_key';
$OMDB_API_KEY = 'your_actual_omdb_key';
```

### Step 3: Test the API

```bash
# Test check endpoint
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=check"

# Should return JSON with database statistics
```

### Step 4: Run First Integrity Check

**Option A: Via GitHub Actions (Recommended)**
1. Go to https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions
2. Click "MOVIESHOWS Database Integrity Check"
3. Click "Run workflow"
4. Select mode: `check`
5. Click "Run workflow"

**Option B: Via HTTP API**
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=check"
```

---

## 🚀 Running Fixes

### Fix Missing TMDB/IMDB IDs

**GitHub Actions:**
- Workflow: `MOVIESHOWS Database Integrity Check`
- Mode: `fix-ids`
- Limit: `200`

**HTTP API:**
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=fix_ids&limit=200"
```

### Sync Metadata

**GitHub Actions:**
- Workflow: `MOVIESHOWS Database Integrity Check`
- Mode: `sync-metadata`
- Limit: `200`

**HTTP API:**
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=sync_metadata&limit=200"
```

### Update Streaming Availability

**GitHub Actions:**
- Workflow: `MOVIESHOWS Streaming Availability Update`
- Region: `US` (or `ALL`)
- Limit: `200`

**HTTP API:**
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=update_streaming&region=US&limit=200"
```

---

## 📅 Automated Schedule

Once set up, these run automatically:

| Task | Schedule | Workflow |
|------|----------|----------|
| Database Integrity Check | Weekly (Sundays 11 PM EST) | `movieshows-database-integrity.yml` |
| Streaming Availability | Daily (10 PM EST) | `movieshows-streaming-availability.yml` |

---

## 🔍 Verification Steps

After running fixes, verify improvements:

```bash
# Get full report
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=full_report"
```

Check for:
- Reduced `missing_tmdb` count
- Reduced `missing_imdb_rating` count
- Increased `streaming_coverage` percentage
- Reduced `trailers_with_errors` count

---

## 🆘 Troubleshooting

### "Unauthorized" Error
- Check that `key` parameter matches `$VALID_KEY` in PHP file

### "Database connection failed"
- Verify DB_HOST, DB_USER, DB_PASSWORD secrets are correct
- Check that database allows connections from GitHub Actions IPs

### "TMDB_API_KEY not configured"
- Set TMDB_API_KEY secret in GitHub
- Or edit database_maintenance.php to hardcode the key

### Rate Limiting
- The API limits to 10 requests per minute per IP
- GitHub Actions handles rate limiting automatically

---

## 📊 Expected Timeline

For a database with ~5000 movies:

| Task | Time | Records/Hour |
|------|------|--------------|
| Fix missing IDs | ~2 hours | ~400/hour |
| Sync metadata | ~2 hours | ~400/hour |
| Fix ratings | ~1 hour | ~600/hour |
| Update streaming | ~2 hours | ~400/hour |
| Verify YouTube | ~3 hours | ~100/hour (browser) |

**Total: 10-12 hours for complete enrichment**

Run in batches of 100-200 to avoid timeouts.

---

## ✅ Success Criteria

Your database is fully enriched when:

- [ ] >95% of movies have TMDB IDs
- [ ] >90% of movies have IMDB ratings
- [ ] >80% of movies have streaming platform data
- [ ] >95% of trailers are active/error-free
- [ ] All movies have descriptions and posters

---

## Next Actions

1. ✅ **Set GitHub Secrets** (5 minutes)
2. ✅ **Upload database_maintenance.php** (5 minutes)
3. ✅ **Test API endpoint** (2 minutes)
4. ✅ **Run first integrity check** (5 minutes)
5. ✅ **Schedule fixes based on gaps found**

**All code is ready - just configure and deploy!**
