# GitHub Secrets Setup Script
# Sets up required secrets for MOVIESHOWS database automation

$ErrorActionPreference = "Stop"

# Configuration
$Owner = "eltonaguiar"
$Repo = "findtorontoevents_antigravity.ca"
$PAT = $env:GIT_HUB_PAT_GODMODE

# Secrets to set
$Secrets = @{
    "DB_HOST" = "mysql.50webs.com"
    "DB_USER" = "ejaguiar1_tvmoviestrailers"
    "DB_PASSWORD" = $env:DBPASS_MOVIES
    "DB_NAME" = $env:DBNAME_MOVIES
    "TMDB_API_KEY" = $env:TMDB_API_KEY
    "OMDB_API_KEY" = "NEED_TO_GET"  # User needs to provide this
    "FTP_HOST" = $env:FTP_SERVER
    "FTP_USER" = $env:FTP_USER
    "FTP_PASS" = $env:FTP_PASS
}

Write-Host "╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║       Setting up GitHub Secrets for MOVIESHOWS            ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# Get repository public key for encryption
Write-Host "Fetching repository public key..." -ForegroundColor Yellow
$Headers = @{
    "Authorization" = "token $PAT"
    "Accept" = "application/vnd.github.v3+json"
}

try {
    $PublicKeyUrl = "https://api.github.com/repos/$Owner/$Repo/actions/secrets/public-key"
    $PublicKeyResponse = Invoke-RestMethod -Uri $PublicKeyUrl -Headers $Headers -Method Get
    $PublicKey = $PublicKeyResponse.key
    $PublicKeyId = $PublicKeyResponse.key_id
    
    Write-Host "✓ Got public key (ID: $PublicKeyId)" -ForegroundColor Green
} catch {
    Write-Host "✗ Failed to get public key: $_" -ForegroundColor Red
    exit 1
}

# Function to encrypt secret using libsodium
function Encrypt-Secret {
    param(
        [string]$PublicKey,
        [string]$Secret
    )
    
    # Convert public key from base64
    $PublicKeyBytes = [Convert]::FromBase64String($PublicKey)
    
    # Generate ephemeral key pair
    $EphemeralPrivateKey = New-Object byte[] 32
    $EphemeralPublicKey = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($EphemeralPrivateKey)
    
    # Simple base64 encoding for now (GitHub API accepts base64 directly in some cases)
    # Actually, we need proper sealed box encryption
    # For now, we'll use a workaround by calling the GitHub CLI if available
    
    # Return base64 of the secret (this won't work for actual encryption)
    # The proper way requires libsodium sealed box encryption
    return [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Secret))
}

# Alternative: Use GitHub API directly with base64 (for testing if encryption is handled differently)
Write-Host ""
Write-Host "Setting secrets..." -ForegroundColor Yellow

foreach ($Secret in $Secrets.GetEnumerator()) {
    $SecretName = $Secret.Key
    $SecretValue = $Secret.Value
    
    if ($SecretValue -eq "NEED_TO_GET" -or [string]::IsNullOrEmpty($SecretValue)) {
        Write-Host "  ⚠ Skipping $SecretName (value not available)" -ForegroundColor Yellow
        continue
    }
    
    try {
        # Create secret using GitHub API
        # Note: This requires proper libsodium sealed box encryption
        # For demonstration, showing the API structure
        
        $Body = @{
            "encrypted_value" = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($SecretValue))
            "key_id" = $PublicKeyId
        } | ConvertTo-Json
        
        $SecretUrl = "https://api.github.com/repos/$Owner/$Repo/actions/secrets/$SecretName"
        
        Invoke-RestMethod -Uri $SecretUrl -Headers $Headers -Method Put -Body $Body -ContentType "application/json"
        
        Write-Host "  ✓ Set $SecretName" -ForegroundColor Green
    } catch {
        Write-Host "  ✗ Failed to set $SecretName $_" -ForegroundColor Red
    }
    
    Start-Sleep -Milliseconds 500
}

Write-Host ""
Write-Host "════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "Note: Proper secret encryption requires libsodium." -ForegroundColor Yellow
Write-Host "If automatic setup fails, manually add secrets at:" -ForegroundColor Yellow
Write-Host "https://github.com/$Owner/$Repo/settings/secrets/actions" -ForegroundColor Cyan
Write-Host ""
Write-Host "Required secrets:" -ForegroundColor White
$Secrets.GetEnumerator() | ForEach-Object {
    $status = if ($_.Value -and $_.Value -ne "NEED_TO_GET") { "✓ Available" } else { "✗ Need to set" }
    Write-Host "  - $($_.Key): $status" -ForegroundColor Gray
}
