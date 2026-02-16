# MOVIESHOWS Remote Automation Guide

**Complete guide for running database integrity checks and fixes on your remote server**

---

## 🚀 Quick Start - Three Ways to Run

### Option 1: GitHub Actions (Recommended - Fully Automated)
The system will run automatically on schedule without any manual intervention.

**Workflows Created:**
1. **Database Integrity Check** - Runs weekly (Sundays 11 PM EST)
2. **Streaming Availability** - Runs daily (10 PM EST)

**Manual Trigger:**
Go to GitHub → Actions → Select workflow → Click "Run workflow"

### Option 2: HTTP API Calls (From GitHub Actions to Your Server)
Trigger scripts directly on your remote server via HTTP.

### Option 3: Direct Server Access (SSH/FTP)
Upload and run scripts directly on your server.

---

## 📋 GitHub Actions Workflows

### Workflow 1: Database Integrity Check
**File:** `.github/workflows/movieshows-database-integrity.yml`

**Schedule:** Weekly (Sundays 4:00 AM UTC / 11:00 PM EST Saturday)

**Modes:**
- `check` - Analyze gaps only
- `fix-ids` - Find missing TMDB/IMDB IDs
- `fix-ratings` - Fetch missing ratings
- `sync-metadata` - Sync TMDB metadata
- `verify-youtube` - Verify trailers with browser
- `full-repair` - Run all fixes

**Manual Run:**
1. Go to https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions
2. Select "MOVIESHOWS Database Integrity Check"
3. Click "Run workflow"
4. Select mode and limit
5. Click "Run workflow"

### Workflow 2: Streaming Availability Update
**File:** `.github/workflows/movieshows-streaming-availability.yml`

**Schedule:** Daily (3:00 AM UTC / 10:00 PM EST)

**Regions:** US, CA, GB, AU, or ALL

**Manual Run:**
1. Go to Actions → "MOVIESHOWS Streaming Availability Update"
2. Select region and limit
3. Click "Run workflow"

---

## Required GitHub Secrets

Set these in your GitHub repository (Settings → Secrets and variables → Actions):

| Secret | Description | Where to Get |
|--------|-------------|--------------|
| `DB_HOST` | Database host | `mysql.50webs.com` |
| `DB_USER` | Database username | `ejaguiar1_tvmoviestrailers` |
| `DB_PASSWORD` | Database password | Your password |
| `DB_NAME` | Database name | `ejaguiar1_tvmoviestrailers` |
| `TMDB_API_KEY` | TMDB API key | https://www.themoviedb.org/settings/api |
| `OMDB_API_KEY` | OMDB API key | http://www.omdbapi.com/apikey.aspx |

---

## 🌐 HTTP API Method (Remote Server)

The `database_maintenance.php` script runs on your server and accepts HTTP requests.

### Deploy to Server

1. **Upload the file:**
   ```bash
   # Local path
   MOVIESHOWS/api/database_maintenance.php
   
   # Upload to server via FTP to:
   /public_html/MOVIESHOWS/api/database_maintenance.php
   ```

2. **Set secure key** (edit the file on server):
   ```php
   $VALID_KEY = 'your_secure_random_key_here';
   $TMDB_API_KEY = 'your_tmdb_api_key';
   $OMDB_API_KEY = 'your_omdb_api_key';
   ```

### API Endpoints

#### Check Database Integrity
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=check"
```

#### Fix Missing TMDB/IMDB IDs
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=fix_ids&limit=100"
```

#### Sync TMDB Metadata
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=sync_metadata&limit=100"
```

#### Fix Missing Ratings
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=fix_ratings&limit=100"
```

#### Update Streaming Availability
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=update_streaming&region=US&limit=200"
```

#### Full Report
```bash
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=full_report"
```

### Sample Response
```json
{
    "status": "success",
    "action": "check",
    "timestamp": "2026-02-16 05:30:00",
    "results": {
        "basic_counts": {
            "total": "5000",
            "movies": "3500",
            "tv_series": "1500"
        },
        "missing_ids": {
            "missing_tmdb": "450",
            "missing_imdb": "800"
        },
        "missing_ratings": {
            "missing_imdb_rating": "1200",
            "missing_tmdb_rating": "450"
        },
        "trailer_status": {
            "total": "4200",
            "active": "3800",
            "with_errors": "150"
        },
        "streaming_coverage": {
            "total_platforms": "25",
            "movies_with_platforms": "3200",
            "coverage_percentage": "64.00"
        }
    }
}
```

---

## 🔧 Direct Server Method

If you have SSH/FTP access to the server, you can run scripts directly.

### Step 1: Upload Scripts
```bash
# Upload these files to your server:
MOVIESHOWS/database_integrity_check.js
MOVIESHOWS/fix_database_gaps.js
MOVIESHOWS/enrich_metadata.js
MOVIESHOWS/check_streaming.js
MOVIESHOWS/package.json
```

### Step 2: Install Dependencies
```bash
ssh user@your-server.com
cd /path/to/MOVIESHOWS
npm install
npx playwright install chromium
```

### Step 3: Run Scripts
```bash
# Check integrity
node database_integrity_check.js --detailed

# Fix gaps
node fix_database_gaps.js --mode=fix-ids --tmdb-key=XXX --limit=100
node fix_database_gaps.js --mode=sync-tmdb --tmdb-key=XXX --limit=100
node check_streaming.js --api-key=XXX --limit=200
```

---

## 📊 Recommended Schedule

| Task | Frequency | Method |
|------|-----------|--------|
| Database integrity check | Weekly | GitHub Actions |
| Streaming availability | Daily | GitHub Actions |
| Fix missing IDs | Weekly | GitHub Actions or HTTP API |
| Sync metadata | Weekly | GitHub Actions or HTTP API |
| Verify YouTube trailers | Monthly | Manual with Playwright |
| Full database repair | Monthly | Manual trigger |

---

## 🚨 First Time Setup Checklist

- [ ] **Set GitHub Secrets** (DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, TMDB_API_KEY, OMDB_API_KEY)
- [ ] **Deploy database_maintenance.php** to your server
- [ ] **Configure secure key** in database_maintenance.php
- [ ] **Test API endpoint**: Run a check action via curl
- [ ] **Run initial integrity check** to see current gaps
- [ ] **Run fix_ids** to populate missing TMDB IDs
- [ ] **Run sync_metadata** to fetch movie details
- [ ] **Run update_streaming** to check platform availability

---

## 🔐 Security Notes

1. **Change the default key** in `database_maintenance.php`:
   ```php
   $VALID_KEY = 'your_random_secure_key_here';
   ```

2. **Use HTTPS only** for API calls

3. **Rate limiting** is built-in (10 requests per minute per IP)

4. **Store API keys as environment variables** on your server, not in code

---

## 📝 Example: Complete First Run

```bash
# 1. Check current state
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=check"

# 2. Fix missing IDs (run multiple times if needed)
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=fix_ids&limit=200"

# 3. Sync metadata
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=sync_metadata&limit=200"

# 4. Fix ratings
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=fix_ratings&limit=200"

# 5. Update streaming availability
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=update_streaming&region=US&limit=300"

# 6. Check final state
curl "https://findtorontoevents.ca/MOVIESHOWS/api/database_maintenance.php?key=YOUR_KEY&action=full_report"
```

---

## 🎯 Monitoring

All actions are logged. Check the results:
- GitHub Actions: Actions tab → Select workflow → View logs
- HTTP API: Returns JSON with full results
- Artifacts: Download reports from workflow runs

---

## Need Help?

1. **Check GitHub Actions logs** for error details
2. **Verify secrets are set correctly**
3. **Test database connection** with a simple PHP script
4. **Check API keys are valid** by testing TMDB/OMDB endpoints directly
