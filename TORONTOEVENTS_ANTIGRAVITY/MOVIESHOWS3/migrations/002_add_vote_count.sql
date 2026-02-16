-- Add vote_count column to track rating reliability
-- Movies with low vote counts (<10) should show a warning or no rating

ALTER TABLE movies
ADD COLUMN vote_count INT DEFAULT 0 COMMENT 'Number of votes for the rating (from TMDB)';

-- Add index for filtering
CREATE INDEX idx_vote_count ON movies(vote_count);
