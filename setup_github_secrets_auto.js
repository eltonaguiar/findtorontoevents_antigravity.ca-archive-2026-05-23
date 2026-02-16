#!/usr/bin/env node
/**
 * Automated GitHub Secrets Setup Script
 * Uses GitHub API with libsodium sealed box encryption
 */

const https = require('https');
const sodium = require('libsodium-wrappers');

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
  MAINTENANCE_KEY: process.env.MAINTENANCE_KEY || require('crypto').randomUUID(),
};

// Make HTTPS request
function request(method, path, data = null) {
  return new Promise((resolve, reject) => {
    const options = {
      hostname: 'api.github.com',
      port: 443,
      path: path,
      method: method,
      headers: {
        'Authorization': `token ${PAT}`,
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': 'GitHub-Secrets-Setup',
      },
    };

    if (data) {
      options.headers['Content-Type'] = 'application/json';
    }

    const req = https.request(options, (res) => {
      let body = '';
      res.on('data', (chunk) => body += chunk);
      res.on('end', () => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(body ? JSON.parse(body) : {});
        } else {
          reject(new Error(`HTTP ${res.statusCode}: ${body}`));
        }
      });
    });

    req.on('error', reject);
    if (data) req.write(JSON.stringify(data));
    req.end();
  });
}

// Get repository public key
async function getPublicKey() {
  return await request('GET', `/repos/${OWNER}/${REPO}/actions/secrets/public-key`);
}

// Encrypt secret value using libsodium sealed box
async function encryptSecret(publicKey, secretValue) {
  await sodium.ready;
  
  // Convert base64 public key to binary
  const publicKeyBytes = sodium.from_base64(publicKey, sodium.base64_variants.ORIGINAL);
  
  // Encrypt the secret using sealed box
  const encrypted = sodium.crypto_box_seal(
    sodium.from_string(secretValue),
    publicKeyBytes
  );
  
  // Return as base64
  return sodium.to_base64(encrypted, sodium.base64_variants.ORIGINAL);
}

// Set a secret
async function setSecret(secretName, secretValue, publicKey, keyId) {
  const encryptedValue = await encryptSecret(publicKey, secretValue);
  
  await request('PUT', `/repos/${OWNER}/${REPO}/actions/secrets/${secretName}`, {
    encrypted_value: encryptedValue,
    key_id: keyId,
  });
}

// Main
async function main() {
  console.log('╔════════════════════════════════════════════════════════════╗');
  console.log('║       GitHub Secrets Auto-Setup                            ║');
  console.log('╚════════════════════════════════════════════════════════════╝');
  console.log();

  if (!PAT) {
    console.error('✗ Error: GIT_HUB_PAT_GODMODE environment variable not set');
    process.exit(1);
  }

  // Filter out empty secrets
  const secretsToSet = Object.entries(SECRETS).filter(([_, v]) => v);
  console.log(`Found ${secretsToSet.length} secrets to set\n`);

  try {
    // Get public key
    console.log('Fetching repository public key...');
    const { key, key_id } = await getPublicKey();
    console.log('✓ Got public key\n');

    // Set each secret
    let successCount = 0;
    for (const [name, value] of secretsToSet) {
      const masked = value.length > 8 
        ? value.substring(0, 4) + '****' + value.substring(value.length - 4)
        : '****';
      
      process.stdout.write(`Setting ${name} (${masked})... `);
      try {
        await setSecret(name, value, key, key_id);
        console.log('✓');
        successCount++;
      } catch (err) {
        console.log('✗');
        console.error(`  Error: ${err.message}`);
      }
    }

    console.log(`\n════════════════════════════════════════════════════════════`);
    console.log(`Successfully set ${successCount}/${secretsToSet.length} secrets`);
    console.log();
    
    if (successCount === secretsToSet.length) {
      console.log('✓ All secrets configured successfully!');
      console.log();
      console.log('Next steps:');
      console.log('  1. Verify secrets at:');
      console.log(`     https://github.com/${OWNER}/${REPO}/settings/secrets/actions`);
      console.log();
      console.log('  2. Run the workflow manually:');
      console.log('     https://github.com/' + OWNER + '/' + REPO + '/actions');
    } else {
      console.log('⚠ Some secrets failed to set. Check errors above.');
    }
    console.log();
    console.log('════════════════════════════════════════════════════════════');

  } catch (err) {
    console.error(`\n✗ Failed: ${err.message}`);
    process.exit(1);
  }
}

main();
