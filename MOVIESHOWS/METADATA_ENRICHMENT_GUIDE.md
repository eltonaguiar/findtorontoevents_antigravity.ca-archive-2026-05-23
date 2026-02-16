# MOVIESHOWS Metadata Enrichment System

A comprehensive system for tagging, organizing, and enriching your movie and TV series database with accurate metadata, IMDB ratings, and streaming platform availability.

## Features

- ✅ **TMDB Integration** - Sync ratings, genres, runtime, cast/crew, posters
- ✅ **OMDB/IMDB Ratings** - IMDB score, Rotten Tomatoes, Metacritic
- ✅ **YouTube Verification** - Playwright-powered trailer validation
- ✅ **Streaming Platforms** - Netflix, Hulu, Disney+, HBO Max, and 25+ more
- ✅ **Database Schema** - Enhanced tables for comprehensive metadata
- ✅ **Automated Sync** - Scheduled updates for accuracy

## Quick Start

### 1. Install Dependencies

```bash
cd MOVIESHOWS
npm install
npx playwright install chromium
```

### 2. Run Setup

```bash
node setup.js
```

This will:
- Check database connection
- Install enhanced database schema
- Verify Playwright installation
- Show current database statistics

### 3. Get API Keys

**TMDB API Key (Free)**
1. Go to https://www.themoviedb.org/settings/api
2. Sign up for a free account
3. Request an API key
4. Copy your API key

**OMDB API Key (Free tier available)**
1. Go to http://www.omdbapi.com/apikey.aspx
2. Choose free tier (1,000 requests/day)
3. Activate via email
4. Copy your API key

### 4. Run Metadata Enrichment

```bash
# Full enrichment (recommended for first run)
node enrich_metadata.js --mode=full-enrich \
  --tmdb-key=YOUR_TMDB_KEY \
  --omdb-key=YOUR_OMDB_KEY \
  --limit=100

# Or run individual steps:

# Sync TMDB data only
node enrich_metadata.js --mode=sync-tmdb --api-key=YOUR_TMDB_KEY --limit=100

# Fetch IMDB/RT/Metacritic ratings
node enrich_metadata.js --mode=fetch-ratings --omdb-key=YOUR_OMDB_KEY --limit=100

# Verify YouTube trailers
node enrich_metadata.js --mode=verify-youtube --limit=50

# Check streaming platform availability
node check_streaming.js --api-key=YOUR_TMDB_KEY --limit=100
```

## Database Schema Enhancements

The system adds these tables and fields:

### Enhanced `movies` Table
- `imdb_rating` - IMDB score (0.0-10.0)
- `imdb_votes` - Number of IMDB votes
- `tmdb_rating` - TMDB score (0.0-10.0)
- `tmdb_votes` - Number of TMDB votes
- `metacritic_rating` - Metacritic score (0-100)
- `rotten_tomatoes_rating` - RT percentage (0-100)
- `mpaa_rating` - G, PG, PG-13, R, NC-17
- `runtime_minutes` - Runtime in minutes
- `tagline` - Movie tagline
- `poster_url` - Poster image URL
- `backdrop_url` - Backdrop image URL
- `budget` - Production budget
- `revenue` - Box office revenue
- `streaming_platforms` - Available platforms (via join table)

### New Tables

**streaming_platforms**
- Stores platform info (Netflix, Hulu, etc.)
- Includes logos and website URLs

**movie_streaming_platforms**
- Links movies to platforms
- Tracks availability type (subscription, rent, buy, free)
- Includes pricing and region info
- Direct links to content on each platform

**genres** & **movie_genres**
- Normalized genre storage
- TMDB genre mapping

**persons** & **movie_cast**
- Cast and crew information
- TMDB person IDs
- Character names and billing order

**keywords** & **movie_keywords**
- Searchable tags for content

**content_verification_log**
- Audit trail of all verification attempts
- Tracks changes and errors

## Usage Examples

### Check Streaming Availability by Region

```bash
# US (default)
node check_streaming.js --api-key=YOUR_KEY --region=US --limit=100

# Canada
node check_streaming.js --api-key=YOUR_KEY --region=CA --limit=50

# UK
node check_streaming.js --api-key=YOUR_KEY --region=GB --limit=50
```

### Verify Specific Movie

```bash
node check_streaming.js --api-key=YOUR_KEY --movie-id=123
```

### Generate Streaming Report

```bash
node check_streaming.js --report
```

### Schedule Regular Updates

Create a cron job or scheduled task:

```bash
# Daily streaming availability check
0 2 * * * cd /path/to/MOVIESHOWS && node check_streaming.js --api-key=KEY --limit=500

# Weekly TMDB sync
0 3 * * 0 cd /path/to/MOVIESHOWS && node enrich_metadata.js --mode=sync-tmdb --api-key=KEY --limit=200

# Monthly YouTube verification
0 4 1 * * cd /path/to/MOVIESHOWS && node enrich_metadata.js --mode=verify-youtube --limit=100
```

## Supported Streaming Platforms

The system tracks 25+ platforms including:

- **Subscription**: Netflix, Hulu, Amazon Prime, Disney+, HBO Max, Paramount+, Apple TV+, Peacock, ESPN+, Discovery+, AMC+, Shudder, Criterion Channel, Mubi, Starz, Showtime
- **Free**: Tubi, Pluto TV, The Roku Channel, Crackle
- **Rent/Buy**: YouTube Movies, Google Play, Apple TV, Vudu
- **Specialty**: Crunchyroll (anime), WWE Network, BritBox, Acorn TV

## API Rate Limits

- **TMDB**: 40 requests per 10 seconds (free tier)
- **OMDB**: 1,000 requests per day (free tier)
- **YouTube (via Playwright)**: No strict limit, but be respectful

The system includes built-in rate limiting to respect these limits.

## Troubleshooting

### Playwright Browser Not Found

```bash
npx playwright install chromium
```

### Database Connection Failed

Check your database credentials in:
- Environment variables (`DB_HOST`, `DB_USER`, etc.)
- Or edit the `DB_CONFIG` in each script

### API Key Invalid

Verify your keys:
```bash
# Test TMDB
curl "https://api.themoviedb.org/3/movie/550?api_key=YOUR_KEY"

# Test OMDB
curl "http://www.omdbapi.com/?i=tt0137523&apikey=YOUR_KEY"
```

### YouTube Verification Failing

YouTube may block automated requests. The system will:
1. Mark trailer as failed
2. Increment error count
3. Try again on next run

For persistent issues, verify trailers manually or use the TMDB API trailer data.

## Database Queries

### Find Movies by Streaming Platform

```sql
SELECT m.title, m.release_year, m.imdb_rating, sp.display_name
FROM movies m
JOIN movie_streaming_platforms msp ON m.id = msp.movie_id
JOIN streaming_platforms sp ON msp.platform_id = sp.id
WHERE sp.name = 'netflix'
  AND msp.is_available = TRUE
ORDER BY m.imdb_rating DESC
LIMIT 20;
```

### Find Highest Rated Movies Available to Stream

```sql
SELECT m.title, m.release_year, m.imdb_rating, 
       GROUP_CONCAT(DISTINCT sp.display_name) as platforms
FROM movies m
JOIN movie_streaming_platforms msp ON m.id = msp.movie_id
JOIN streaming_platforms sp ON msp.platform_id = sp.id
WHERE m.imdb_rating >= 7.0
  AND msp.availability_type = 'subscription'
  AND msp.is_available = TRUE
GROUP BY m.id
ORDER BY m.imdb_rating DESC
LIMIT 20;
```

### Find Movies with Verified Trailers

```sql
SELECT m.title, t.youtube_id, t.view_count, t.duration
FROM movies m
JOIN trailers t ON m.id = t.movie_id
WHERE t.is_active = TRUE
  AND t.error_count = 0
  AND t.last_checked > DATE_SUB(NOW(), INTERVAL 30 DAY)
ORDER BY t.view_count DESC
LIMIT 20;
```

## File Structure

```
MOVIESHOWS/
├── database_enhancement.sql    # Schema enhancements
├── setup.js                    # Setup and configuration
├── enrich_metadata.js          # Main enrichment tool
├── check_streaming.js          # Streaming availability checker
├── METADATA_ENRICHMENT_GUIDE.md # This guide
└── package.json                # Dependencies
```

## Next Steps

1. **Run initial enrichment** on your existing movie database
2. **Set up scheduled syncs** to keep data fresh
3. **Integrate with frontend** to display streaming availability
4. **Add more regions** if you have international users
5. **Implement user preferences** for favorite platforms

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review API documentation:
   - TMDB: https://developers.themoviedb.org/3
   - OMDB: http://www.omdbapi.com/
3. Check Playwright docs: https://playwright.dev/
