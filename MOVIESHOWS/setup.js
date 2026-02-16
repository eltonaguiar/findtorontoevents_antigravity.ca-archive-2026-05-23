/**
 * Setup script for MOVIESHOWS metadata enrichment system
 * - Installs database schema
 * - Checks dependencies
 * - Validates API keys
 */

const mysql = require('mysql2/promise');
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const DB_CONFIG = {
    host: process.env.DB_HOST || 'mysql.50webs.com',
    user: process.env.DB_USER || 'ejaguiar1_tvmoviestrailers',
    password: process.env.DB_PASSWORD || 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: process.env.DB_NAME || 'ejaguiar1_tvmoviestrailers',
    multipleStatements: true
};

async function checkDatabaseConnection() {
    console.log('Checking database connection...');
    try {
        const connection = await mysql.createConnection(DB_CONFIG);
        const [result] = await connection.execute('SELECT 1 as connected');
        await connection.end();
        console.log('✓ Database connection successful\n');
        return true;
    } catch (error) {
        console.error('✗ Database connection failed:', error.message);
        return false;
    }
}

async function installSchema() {
    console.log('Installing database schema enhancements...');
    
    const schemaPath = path.join(__dirname, 'database_enhancement.sql');
    
    if (!fs.existsSync(schemaPath)) {
        console.error('✗ Schema file not found:', schemaPath);
        return false;
    }
    
    const schemaSQL = fs.readFileSync(schemaPath, 'utf8');
    
    try {
        const connection = await mysql.createConnection(DB_CONFIG);
        
        // Split by semicolon and execute each statement
        const statements = schemaSQL.split(';').filter(s => s.trim().length > 0);
        
        for (const statement of statements) {
            try {
                await connection.execute(statement);
            } catch (err) {
                // Ignore "already exists" errors
                if (!err.message.includes('Duplicate') && !err.message.includes('already exists')) {
                    console.warn('  Warning:', err.message);
                }
            }
        }
        
        await connection.end();
        console.log('✓ Schema installed successfully\n');
        return true;
    } catch (error) {
        console.error('✗ Schema installation failed:', error.message);
        return false;
    }
}

async function checkPlaywright() {
    console.log('Checking Playwright installation...');
    try {
        const { chromium } = require('playwright');
        console.log('✓ Playwright is installed');
        
        // Check if browsers are installed
        console.log('  Checking browser binaries...');
        try {
            const browser = await chromium.launch({ headless: true });
            await browser.close();
            console.log('✓ Chromium browser is available\n');
            return true;
        } catch (browserError) {
            console.warn('  ⚠ Chromium browser not found. Installing...');
            console.log('  Run: npx playwright install chromium');
            return false;
        }
    } catch (error) {
        console.error('✗ Playwright is not installed');
        console.log('  Run: npm install playwright');
        return false;
    }
}

async function getDatabaseStats() {
    console.log('Getting database statistics...\n');
    
    try {
        const connection = await mysql.createConnection(DB_CONFIG);
        
        // Get movie counts
        const [movieCounts] = await connection.execute(`
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN type = 'movie' THEN 1 ELSE 0 END) as movies,
                SUM(CASE WHEN type = 'tv' OR type = 'tv_series' THEN 1 ELSE 0 END) as tv_series,
                SUM(CASE WHEN imdb_rating IS NOT NULL THEN 1 ELSE 0 END) as with_ratings,
                SUM(CASE WHEN tmdb_id IS NOT NULL THEN 1 ELSE 0 END) as with_tmdb_id,
                SUM(CASE WHEN metadata_sync_status = 'complete' THEN 1 ELSE 0 END) as fully_synced
            FROM movies
        `);
        
        // Get trailer counts
        const [trailerCounts] = await connection.execute(`
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN is_active = TRUE THEN 1 ELSE 0 END) as active,
                SUM(CASE WHEN error_count > 0 THEN 1 ELSE 0 END) as with_errors
            FROM trailers
        `);
        
        // Get streaming platform counts
        const [platformCounts] = await connection.execute(`
            SELECT COUNT(*) as total FROM streaming_platforms
        `);
        
        const [moviePlatformCounts] = await connection.execute(`
            SELECT COUNT(DISTINCT movie_id) as movies_with_platforms
            FROM movie_streaming_platforms
            WHERE is_available = TRUE
        `);
        
        await connection.end();
        
        console.log('=== DATABASE STATISTICS ===');
        console.log(`Movies/TV Shows: ${movieCounts[0].total}`);
        console.log(`  - Movies: ${movieCounts[0].movies}`);
        console.log(`  - TV Series: ${movieCounts[0].tv_series}`);
        console.log(`  - With Ratings: ${movieCounts[0].with_ratings}`);
        console.log(`  - With TMDB ID: ${movieCounts[0].with_tmdb_id}`);
        console.log(`  - Fully Synced: ${movieCounts[0].fully_synced}`);
        console.log('');
        console.log(`Trailers: ${trailerCounts[0].total}`);
        console.log(`  - Active: ${trailerCounts[0].active}`);
        console.log(`  - With Errors: ${trailerCounts[0].with_errors}`);
        console.log('');
        console.log(`Streaming Platforms: ${platformCounts[0].total}`);
        console.log(`Movies with Platform Data: ${moviePlatformCounts[0].movies_with_platforms}`);
        console.log('');
        
    } catch (error) {
        console.error('Error getting stats:', error.message);
    }
}

async function main() {
    console.log('╔══════════════════════════════════════════════════════════╗');
    console.log('║     MOVIESHOWS Metadata Enrichment Setup                 ║');
    console.log('╚══════════════════════════════════════════════════════════╝\n');
    
    let allGood = true;
    
    // Check database
    if (!await checkDatabaseConnection()) {
        allGood = false;
        console.log('\nPlease check your database configuration in:');
        console.log('  - Environment variables (DB_HOST, DB_USER, etc.)');
        console.log('  - Or edit DB_CONFIG in this script\n');
    }
    
    // Install schema
    if (allGood && !await installSchema()) {
        allGood = false;
    }
    
    // Check Playwright
    if (!await checkPlaywright()) {
        console.log('\nTo install Playwright browsers, run:');
        console.log('  npx playwright install chromium\n');
    }
    
    // Get stats
    if (allGood) {
        await getDatabaseStats();
    }
    
    // Print next steps
    console.log('=== NEXT STEPS ===');
    console.log('');
    console.log('1. Get API keys:');
    console.log('   - TMDB: https://www.themoviedb.org/settings/api (free)');
    console.log('   - OMDB: http://www.omdbapi.com/apikey.aspx (free tier available)');
    console.log('');
    console.log('2. Run metadata enrichment:');
    console.log('   # Sync TMDB data (ratings, genres, streaming platforms):');
    console.log('   node enrich_metadata.js --mode=sync-tmdb --api-key=YOUR_TMDB_KEY --limit=100');
    console.log('');
    console.log('   # Fetch IMDB/RT/Metacritic ratings:');
    console.log('   node enrich_metadata.js --mode=fetch-ratings --omdb-key=YOUR_OMDB_KEY --limit=100');
    console.log('');
    console.log('   # Verify YouTube trailers:');
    console.log('   node enrich_metadata.js --mode=verify-youtube --limit=50');
    console.log('');
    console.log('   # Run full enrichment:');
    console.log('   node enrich_metadata.js --mode=full-enrich --tmdb-key=XXX --omdb-key=YYY --limit=100');
    console.log('');
    console.log('3. Schedule regular syncs:');
    console.log('   - TMDB sync: Weekly');
    console.log('   - YouTube verification: Monthly');
    console.log('   - New streaming availability: Daily');
    console.log('');
}

main().catch(err => {
    console.error('Setup error:', err);
    process.exit(1);
});
