#!/usr/bin/env node
/**
 * GitHub Secrets Setup Script
 * Sets up required secrets for MOVIESHOWS database automation
 */

const https = require('https');

// Configuration
const OWNER = 'eltonaguiar';
const REPO = 'findtorontoevents_antigravity.ca';
const PAT = process.env.GIT_HUB_PAT_GODMODE;

// Secrets from environment
const SECRETS = {
  DB_HOST: 'mysql.50webs.com',
  DB_USER: 'ejaguiar1_tvmoviestrailers',
  DB_PASSWORD: process.env.DBPASS_MOVIES,
  DB_NAME: process.env.DBNAME_MOVIES,
  TMDB_API_KEY: process.env.TMDB_API_KEY,
  OMDB_API_KEY: process.env.OMDB_API_KEY || '',
  FTP_HOST: process.env.FTP_SERVER,
  FTP_USER: process.env.FTP_USER,
  FTP_PASS: process.env.FTP_PASS,
};

// Simple base64 encoding for libsodium sealed box would require the sodium library
// For now, we'll output the values and instructions

console.log('╔════════════════════════════════════════════════════════════╗');
console.log('║       GitHub Secrets Setup for MOVIESHOWS                 ║');
console.log('╚════════════════════════════════════════════════════════════╝');
console.log();

if (!PAT) {
  console.error('✗ Error: GIT_HUB_PAT_GODMODE environment variable not set');
  process.exit(1);
}

console.log('Checking available secrets from environment...\n');

const available = {};
const missing = [];

for (const [key, value] of Object.entries(SECRETS)) {
  if (value) {
    available[key] = value;
  } else {
    missing.push(key);
  }
}

console.log(`✓ Found ${Object.keys(available).length} secrets with values`);
if (missing.length > 0) {
  console.log(`⚠ Missing values for: ${missing.join(', ')}`);
}
console.log();

// Display the secrets URL
console.log('════════════════════════════════════════════════════════════');
console.log('ACTION REQUIRED: Set these secrets manually at:');
console.log(`https://github.com/${OWNER}/${REPO}/settings/secrets/actions`);
console.log();
console.log('Or use the GitHub CLI (if installed):');
console.log('  gh auth login');
console.log(`  cd ${REPO}`);
console.log();

// Output each secret with gh command
console.log('Run these commands:');
console.log();

for (const [key, value] of Object.entries(available)) {
  const masked = value.length > 8 
    ? value.substring(0, 4) + '****' + value.substring(value.length - 4)
    : '****';
  console.log(`# ${key}: ${masked}`);
  console.log(`gh secret set ${key} --body "${value}"`);
  console.log();
}

if (!SECRETS.OMDB_API_KEY) {
  console.log('⚠ NOTE: OMDB_API_KEY is not set in environment.');
  console.log('  Get free key at: http://www.omdbapi.com/apikey.aspx');
  console.log();
}

console.log('════════════════════════════════════════════════════════════');
console.log('Once secrets are set, workflows will run automatically!');
console.log();
console.log('Manual trigger a workflow:');
console.log('  1. Go to https://github.com/' + OWNER + '/' + REPO + '/actions');
console.log('  2. Select "MOVIESHOWS Database Integrity Check"');
console.log('  3. Click "Run workflow"');
console.log();
