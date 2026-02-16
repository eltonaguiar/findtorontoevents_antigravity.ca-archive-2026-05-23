-- ============================================================================
-- MOVIESHOWS DATABASE ENHANCEMENT SCHEMA
-- Adds comprehensive metadata tagging, IMDB ratings, and streaming platforms
-- ============================================================================

-- Add new columns to movies table for enhanced metadata
ALTER TABLE movies 
ADD COLUMN IF NOT EXISTS imdb_rating DECIMAL(3,1) DEFAULT NULL COMMENT 'IMDB rating (0.0-10.0)',
ADD COLUMN IF NOT EXISTS imdb_votes INT DEFAULT NULL COMMENT 'Number of IMDB votes',
ADD COLUMN IF NOT EXISTS tmdb_rating DECIMAL(3,1) DEFAULT NULL COMMENT 'TMDB rating (0.0-10.0)',
ADD COLUMN IF NOT EXISTS tmdb_votes INT DEFAULT NULL COMMENT 'Number of TMDB votes',
ADD COLUMN IF NOT EXISTS metacritic_rating INT DEFAULT NULL COMMENT 'Metacritic score (0-100)',
ADD COLUMN IF NOT EXISTS rotten_tomatoes_rating INT DEFAULT NULL COMMENT 'Rotten Tomatoes % (0-100)',
ADD COLUMN IF NOT EXISTS mpaa_rating VARCHAR(10) DEFAULT NULL COMMENT 'MPAA rating (G, PG, PG-13, R, NC-17)',
ADD COLUMN IF NOT EXISTS runtime_minutes INT DEFAULT NULL COMMENT 'Runtime in minutes',
ADD COLUMN IF NOT EXISTS tagline VARCHAR(500) DEFAULT NULL COMMENT 'Movie tagline',
ADD COLUMN IF NOT EXISTS original_language VARCHAR(10) DEFAULT NULL COMMENT 'ISO 639-1 language code',
ADD COLUMN IF NOT EXISTS origin_country VARCHAR(100) DEFAULT NULL COMMENT 'Country of origin',
ADD COLUMN IF NOT EXISTS budget BIGINT DEFAULT NULL COMMENT 'Production budget in USD',
ADD COLUMN IF NOT EXISTS revenue BIGINT DEFAULT NULL COMMENT 'Box office revenue in USD',
ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT NULL COMMENT 'Released, Post Production, etc',
ADD COLUMN IF NOT EXISTS homepage_url VARCHAR(500) DEFAULT NULL COMMENT 'Official website',
ADD COLUMN IF NOT EXISTS poster_url VARCHAR(500) DEFAULT NULL COMMENT 'Poster image URL',
ADD COLUMN IF NOT EXISTS backdrop_url VARCHAR(500) DEFAULT NULL COMMENT 'Backdrop image URL',
ADD COLUMN IF NOT EXISTS last_metadata_sync TIMESTAMP NULL DEFAULT NULL COMMENT 'Last time metadata was synced',
ADD COLUMN IF NOT EXISTS metadata_sync_status ENUM('pending', 'syncing', 'complete', 'error') DEFAULT 'pending';

-- Create streaming platforms table
CREATE TABLE IF NOT EXISTS streaming_platforms (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE COMMENT 'Platform name (Netflix, Hulu, etc)',
    display_name VARCHAR(100) NOT NULL COMMENT 'Display name for UI',
    logo_url VARCHAR(500) DEFAULT NULL COMMENT 'Platform logo URL',
    website_url VARCHAR(500) DEFAULT NULL COMMENT 'Platform website',
    region VARCHAR(10) DEFAULT 'US' COMMENT 'Region code (US, CA, UK, etc)',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_active (is_active),
    INDEX idx_region (region)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create movie-platform availability junction table
CREATE TABLE IF NOT EXISTS movie_streaming_platforms (
    id INT AUTO_INCREMENT PRIMARY KEY,
    movie_id INT NOT NULL,
    platform_id INT NOT NULL,
    availability_type ENUM('subscription', 'rent', 'buy', 'free', 'ads') DEFAULT 'subscription' 
        COMMENT 'How the content is available',
    price_rent DECIMAL(5,2) DEFAULT NULL COMMENT 'Rental price in USD',
    price_buy DECIMAL(5,2) DEFAULT NULL COMMENT 'Purchase price in USD',
    currency VARCHAR(3) DEFAULT 'USD',
    quality VARCHAR(20) DEFAULT NULL COMMENT 'HD, 4K, SD',
    link_url VARCHAR(500) DEFAULT NULL COMMENT 'Direct link to content on platform',
    region VARCHAR(10) DEFAULT 'US' COMMENT 'Region availability',
    available_from DATE DEFAULT NULL COMMENT 'When it becomes available',
    available_until DATE DEFAULT NULL COMMENT 'When it expires',
    last_checked TIMESTAMP NULL DEFAULT NULL,
    is_available BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (platform_id) REFERENCES streaming_platforms(id) ON DELETE CASCADE,
    UNIQUE KEY unique_movie_platform_region (movie_id, platform_id, availability_type, region),
    INDEX idx_movie_availability (movie_id, is_available),
    INDEX idx_platform_region (platform_id, region)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create genres lookup table (normalized)
CREATE TABLE IF NOT EXISTS genres (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tmdb_id INT UNIQUE,
    name VARCHAR(50) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create movie-genres junction table
CREATE TABLE IF NOT EXISTS movie_genres (
    movie_id INT NOT NULL,
    genre_id INT NOT NULL,
    PRIMARY KEY (movie_id, genre_id),
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (genre_id) REFERENCES genres(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create cast/crew table
CREATE TABLE IF NOT EXISTS persons (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tmdb_id INT UNIQUE,
    imdb_id VARCHAR(20) UNIQUE,
    name VARCHAR(255) NOT NULL,
    profile_url VARCHAR(500) DEFAULT NULL,
    bio TEXT,
    birth_date DATE DEFAULT NULL,
    death_date DATE DEFAULT NULL,
    place_of_birth VARCHAR(255) DEFAULT NULL,
    homepage VARCHAR(500) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create movie cast table
CREATE TABLE IF NOT EXISTS movie_cast (
    id INT AUTO_INCREMENT PRIMARY KEY,
    movie_id INT NOT NULL,
    person_id INT NOT NULL,
    character_name VARCHAR(255) DEFAULT NULL,
    order_index INT DEFAULT 0 COMMENT 'Billing order',
    is_cast BOOLEAN DEFAULT TRUE COMMENT 'TRUE=cast, FALSE=crew',
    job VARCHAR(100) DEFAULT NULL COMMENT 'Job for crew (Director, Writer, etc)',
    department VARCHAR(100) DEFAULT NULL COMMENT 'Department for crew',
    UNIQUE KEY unique_movie_person_job (movie_id, person_id, job),
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (person_id) REFERENCES persons(id) ON DELETE CASCADE,
    INDEX idx_movie_order (movie_id, order_index)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create keywords/tags table for better searchability
CREATE TABLE IF NOT EXISTS keywords (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tmdb_id INT UNIQUE,
    name VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create movie-keywords junction table
CREATE TABLE IF NOT EXISTS movie_keywords (
    movie_id INT NOT NULL,
    keyword_id INT NOT NULL,
    PRIMARY KEY (movie_id, keyword_id),
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (keyword_id) REFERENCES keywords(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create production companies table
CREATE TABLE IF NOT EXISTS production_companies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tmdb_id INT UNIQUE,
    name VARCHAR(255) NOT NULL,
    logo_url VARCHAR(500) DEFAULT NULL,
    origin_country VARCHAR(10) DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create movie-production companies junction
CREATE TABLE IF NOT EXISTS movie_production_companies (
    movie_id INT NOT NULL,
    company_id INT NOT NULL,
    PRIMARY KEY (movie_id, company_id),
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES production_companies(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create content verification log table
CREATE TABLE IF NOT EXISTS content_verification_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    movie_id INT NOT NULL,
    verification_type ENUM('youtube', 'imdb', 'tmdb', 'streaming', 'trailer') NOT NULL,
    status ENUM('verified', 'failed', 'pending') DEFAULT 'pending',
    old_value TEXT DEFAULT NULL,
    new_value TEXT DEFAULT NULL,
    error_message TEXT DEFAULT NULL,
    verified_at TIMESTAMP NULL DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    INDEX idx_movie_type (movie_id, verification_type),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- SEED DATA
-- ============================================================================

-- Insert common streaming platforms
INSERT INTO streaming_platforms (name, display_name, website_url, region, is_active) VALUES
('netflix', 'Netflix', 'https://www.netflix.com', 'US', TRUE),
('hulu', 'Hulu', 'https://www.hulu.com', 'US', TRUE),
('amazon_prime', 'Amazon Prime Video', 'https://www.amazon.com/primevideo', 'US', TRUE),
('disney_plus', 'Disney+', 'https://www.disneyplus.com', 'US', TRUE),
('hbo_max', 'Max (HBO Max)', 'https://www.max.com', 'US', TRUE),
('paramount_plus', 'Paramount+', 'https://www.paramountplus.com', 'US', TRUE),
('apple_tv', 'Apple TV+', 'https://tv.apple.com', 'US', TRUE),
('peacock', 'Peacock', 'https://www.peacocktv.com', 'US', TRUE),
('youtube_movies', 'YouTube Movies', 'https://www.youtube.com/movies', 'US', TRUE),
('google_play', 'Google Play Movies', 'https://play.google.com/store/movies', 'US', TRUE),
('itunes', 'iTunes', 'https://www.apple.com/itunes/', 'US', TRUE),
('vudu', 'Vudu', 'https://www.vudu.com', 'US', TRUE),
('crackle', 'Crackle', 'https://www.crackle.com', 'US', TRUE),
('tubi', 'Tubi', 'https://tubitv.com', 'US', TRUE),
('pluto_tv', 'Pluto TV', 'https://pluto.tv', 'US', TRUE),
('roku_channel', 'The Roku Channel', 'https://therokuchannel.roku.com', 'US', TRUE),
('shudder', 'Shudder', 'https://www.shudder.com', 'US', TRUE),
('criterion_channel', 'Criterion Channel', 'https://www.criterionchannel.com', 'US', TRUE),
('mubi', 'Mubi', 'https://mubi.com', 'US', TRUE),
('starz', 'Starz', 'https://www.starz.com', 'US', TRUE),
('showtime', 'Showtime', 'https://www.showtime.com', 'US', TRUE),
('amc_plus', 'AMC+', 'https://www.amcplus.com', 'US', TRUE),
('discovery_plus', 'Discovery+', 'https://www.discoveryplus.com', 'US', TRUE),
('espn_plus', 'ESPN+', 'https://plus.espn.com', 'US', TRUE),
('crunchyroll', 'Crunchyroll', 'https://www.crunchyroll.com', 'US', TRUE)
ON DUPLICATE KEY UPDATE name=name;

-- Insert standard genres
INSERT INTO genres (tmdb_id, name) VALUES
(28, 'Action'),
(12, 'Adventure'),
(16, 'Animation'),
(35, 'Comedy'),
(80, 'Crime'),
(99, 'Documentary'),
(18, 'Drama'),
(10751, 'Family'),
(14, 'Fantasy'),
(36, 'History'),
(27, 'Horror'),
(10402, 'Music'),
(9648, 'Mystery'),
(10749, 'Romance'),
(878, 'Science Fiction'),
(10770, 'TV Movie'),
(53, 'Thriller'),
(10752, 'War'),
(37, 'Western'),
(10759, 'Action & Adventure'),
(10762, 'Kids'),
(10763, 'News'),
(10764, 'Reality'),
(10765, 'Sci-Fi & Fantasy'),
(10766, 'Soap'),
(10767, 'Talk'),
(10768, 'War & Politics')
ON DUPLICATE KEY UPDATE tmdb_id=tmdb_id;

-- ============================================================================
-- INDEXES FOR PERFORMANCE
-- ============================================================================

-- Add indexes for common queries
CREATE INDEX IF NOT EXISTS idx_movies_rating ON movies(imdb_rating);
CREATE INDEX IF NOT EXISTS idx_movies_year_rating ON movies(release_year, imdb_rating);
CREATE INDEX IF NOT EXISTS idx_movies_sync_status ON movies(metadata_sync_status);
CREATE INDEX IF NOT EXISTS idx_movies_last_sync ON movies(last_metadata_sync);
CREATE INDEX IF NOT EXISTS idx_trailer_checks ON trailers(last_checked, error_count);
