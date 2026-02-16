/**
 * Provider Tags Analysis Script
 * Analyzes provider tag data from CSV files and existing database
 * Generates a report on expected vs actual provider tags
 */

const fs = require('fs');
const path = require('path');

const CORRECTIONS_CSV = 'e:/findtorontoevents_antigravity.ca/movies_corrections.csv';
const MISSING_PROVIDERS_CSV = 'e:/findtorontoevents_antigravity.ca/movies_missing_providers.csv';
const REPORT_FILE = 'e:/findtorontoevents_antigravity.ca/provider_analysis_report.json';

// Provider name normalization
const PROVIDER_ALIASES = {
    'netflix': ['netflix', 'netflix standard with ads'],
    'prime video': ['amazon prime video', 'prime video', 'amazon prime', 'prime video with ads', 'amazon prime video with ads'],
    'disney+': ['disney+', 'disney plus'],
    'max': ['max', 'hbo max'],
    'hulu': ['hulu'],
    'apple tv+': ['apple tv+', 'apple tv plus'],
    'paramount+': ['paramount+', 'paramount plus'],
    'peacock': ['peacock', 'peacock premium'],
    'tubi': ['tubi'],
    'crave': ['crave', 'crave amazon channel'],
    'starz': ['starz', 'starz amazon channel'],
    'showtime': ['showtime'],
    'youtube': ['youtube movies', 'youtube'],
    'in theatres': ['in theatres'],
    'coming soon': ['coming soon']
};

function normalizeProvider(providerStr) {
    if (!providerStr) return 'unknown';
    const normalized = providerStr.toLowerCase().trim();
    
    for (const [standard, aliases] of Object.entries(PROVIDER_ALIASES)) {
        if (aliases.includes(normalized)) {
            return standard;
        }
    }
    return normalized;
}

function parseCSVLine(line) {
    const result = [];
    let current = '';
    let inQuotes = false;
    
    for (let i = 0; i < line.length; i++) {
        const char = line[i];
        
        if (char === '"') {
            inQuotes = !inQuotes;
        } else if (char === ',' && !inQuotes) {
            result.push(current.trim());
            current = '';
        } else {
            current += char;
        }
    }
    result.push(current.trim());
    return result;
}

function parseCSV(filename) {
    const content = fs.readFileSync(filename, 'utf-8');
    const lines = content.split('\n').filter(l => l.trim());
    
    const headers = parseCSVLine(lines[0]);
    const data = [];
    
    for (let i = 1; i < lines.length; i++) {
        const values = parseCSVLine(lines[i]);
        const row = {};
        headers.forEach((h, idx) => {
            row[h] = values[idx] || '';
        });
        data.push(row);
    }
    
    return data;
}

function analyzeProviders() {
    console.log('\n' + '='.repeat(80));
    console.log('PROVIDER TAGS ANALYSIS REPORT');
    console.log('='.repeat(80) + '\n');

    // Parse corrections CSV (first 25 entries for validation set)
    const correctionsData = parseCSV(CORRECTIONS_CSV).slice(0, 25);
    
    const report = {
        testDate: new Date().toISOString(),
        moviesAnalyzed: 0,
        withProviderData: 0,
        withoutProviderData: 0,
        providerBreakdown: {},
        categoryBreakdown: {
            streaming: 0,
            theatrical: 0,
            unknown: 0
        },
        movies: []
    };

    console.log('Analyzing first 25 movies from corrections data...\n');

    for (let i = 0; i < correctionsData.length; i++) {
        const row = correctionsData[i];
        const movie = {
            index: i + 1,
            id: row.id,
            title: row.title,
            type: row.type,
            releaseYear: row.release_year,
            tmdbId: row.tmdb_id,
            imdbId: row.imdb_id,
            imdbRating: row.imdb_rating,
            source: row.source,
            trailerUrl: row.trailer_url,
            genre: row.genre,
            action: row.action,
            notes: row.notes,
            voteCount: row.vote_count
        };

        // Parse source field for provider info
        const sourceProviders = row.source ? row.source.split(',').map(s => s.trim()) : [];
        movie.displayedProviders = sourceProviders;
        
        // Normalize providers
        movie.normalizedProviders = sourceProviders.map(normalizeProvider);
        
        // Categorize
        const hasStreaming = movie.normalizedProviders.some(p => 
            !['in theatres', 'coming soon', 'unknown'].includes(p)
        );
        
        const isTheatrical = movie.normalizedProviders.some(p => 
            ['in theatres', 'coming soon'].includes(p)
        );

        if (hasStreaming) {
            movie.category = 'streaming';
            report.categoryBreakdown.streaming++;
        } else if (isTheatrical) {
            movie.category = 'theatrical';
            report.categoryBreakdown.theatrical++;
        } else {
            movie.category = 'unknown';
            report.categoryBreakdown.unknown++;
        }

        // Track provider breakdown
        for (const provider of movie.normalizedProviders) {
            if (!report.providerBreakdown[provider]) {
                report.providerBreakdown[provider] = 0;
            }
            report.providerBreakdown[provider]++;
        }

        // Track if has provider data
        if (movie.displayedProviders.length > 0 && movie.displayedProviders[0] !== '') {
            report.withProviderData++;
        } else {
            report.withoutProviderData++;
        }

        report.movies.push(movie);
        report.moviesAnalyzed++;

        // Print summary
        console.log(`Movie #${movie.index}: "${movie.title}"`);
        console.log(`  Year: ${movie.releaseYear} | Type: ${movie.type}`);
        console.log(`  IMDB Rating: ${movie.imdbRating || 'N/A'} (${row.vote_count} votes)`);
        console.log(`  Source/Providers: ${movie.displayedProviders.join(', ') || 'NONE'}`);
        console.log(`  Category: ${movie.category.toUpperCase()}`);
        console.log(`  Trailer: ${movie.trailerUrl ? 'Yes' : 'No'}`);
        console.log(`  Action Required: ${movie.action || 'None'}`);
        console.log('');
    }

    // Calculate summary statistics
    console.log('='.repeat(80));
    console.log('SUMMARY STATISTICS');
    console.log('='.repeat(80));
    console.log(`\nTotal Movies Analyzed: ${report.moviesAnalyzed}`);
    console.log(`With Provider Data: ${report.withProviderData} (${Math.round(report.withProviderData/report.moviesAnalyzed*100)}%)`);
    console.log(`Without Provider Data: ${report.withoutProviderData} (${Math.round(report.withoutProviderData/report.moviesAnalyzed*100)}%)`);
    
    console.log('\nCategory Breakdown:');
    console.log(`  Streaming: ${report.categoryBreakdown.streaming}`);
    console.log(`  Theatrical: ${report.categoryBreakdown.theatrical}`);
    console.log(`  Unknown: ${report.categoryBreakdown.unknown}`);
    
    console.log('\nProvider Frequency:');
    const sortedProviders = Object.entries(report.providerBreakdown)
        .sort((a, b) => b[1] - a[1]);
    for (const [provider, count] of sortedProviders) {
        console.log(`  ${provider}: ${count}`);
    }

    // Identify movies with potential issues
    console.log('\n' + '='.repeat(80));
    console.log('POTENTIAL ISSUES IDENTIFIED');
    console.log('='.repeat(80));

    const issues = [];
    
    for (const movie of report.movies) {
        // Issue: No provider data
        if (movie.displayedProviders.length === 0 || movie.displayedProviders[0] === '') {
            issues.push({
                movie: movie.title,
                issue: 'MISSING_PROVIDER_DATA',
                details: 'No streaming provider or source information'
            });
        }
        
        // Issue: Has trailer but marked as theatrical
        if (movie.trailerUrl && movie.category === 'theatrical') {
            issues.push({
                movie: movie.title,
                issue: 'THEATRICAL_WITH_TRAILER',
                details: 'Marked as theatrical but has YouTube trailer - should verify streaming availability'
            });
        }
        
        // Issue: Action required
        if (movie.action && movie.action !== '') {
            issues.push({
                movie: movie.title,
                issue: 'ACTION_REQUIRED',
                details: `${movie.action}: ${movie.notes || 'No notes'}`
            });
        }
        
        // Issue: Low vote count (possibly incorrect data)
        if (movie.voteCount && parseInt(movie.voteCount) < 10 && movie.imdbRating !== '0.0') {
            issues.push({
                movie: movie.title,
                issue: 'LOW_CONFIDENCE_DATA',
                details: `Only ${movie.voteCount} votes - verify accuracy`
            });
        }
    }

    if (issues.length > 0) {
        console.log(`\nFound ${issues.length} potential issues:\n`);
        for (const issue of issues) {
            console.log(`  ${issue.movie}`);
            console.log(`    Type: ${issue.issue}`);
            console.log(`    Details: ${issue.details}`);
            console.log('');
        }
    } else {
        console.log('\nNo issues identified in the analyzed data.');
    }

    // Save report
    fs.writeFileSync(REPORT_FILE, JSON.stringify(report, null, 2));
    console.log(`\nFull report saved to: ${REPORT_FILE}`);
    console.log('='.repeat(80) + '\n');

    return report;
}

// Run analysis
if (require.main === module) {
    try {
        analyzeProviders();
    } catch (error) {
        console.error('Error running analysis:', error);
        process.exit(1);
    }
}

module.exports = { analyzeProviders, normalizeProvider };
