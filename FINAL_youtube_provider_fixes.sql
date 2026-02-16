-- ================================================================
-- PRIORITY FIX: YouTube-Detected Provider Mismatches
-- These movies have trailer URLs from provider channels (Netflix,
-- Prime Video, etc.) but are missing provider tags in the database.
-- ================================================================

-- [1] Sentenced to Be a Hero (YouTube channel: Crunchyroll)
UPDATE movies SET source = 'Crunchyroll' WHERE id = 1;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (1, 283, 'Crunchyroll', 0, 1);

-- [4] A Knight of the Seven Kingdoms (YouTube channel: HBO Max)
UPDATE movies SET source = 'Max' WHERE id = 4;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (4, 1899, 'Max', 0, 1);

-- [5] Steal (YouTube channel: Prime Video)
UPDATE movies SET source = 'Prime Video' WHERE id = 5;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (5, 119, 'Prime Video', 0, 1);

-- [13] Primate (YouTube channel: Paramount Pictures UK)
UPDATE movies SET source = 'Paramount+' WHERE id = 13;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (13, 531, 'Paramount+', 0, 1);

-- [14] The Wrecking Crew (YouTube channel: Prime Video)
UPDATE movies SET source = 'Prime Video' WHERE id = 14;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (14, 119, 'Prime Video', 0, 1);

-- [24] Scream 7 (YouTube channel: Paramount Pictures New Zealand)
UPDATE movies SET source = 'Paramount+' WHERE id = 24;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (24, 531, 'Paramount+', 0, 1);

-- [57] The Mandalorian and Grogu (YouTube channel: Star Wars)
UPDATE movies SET source = 'Disney+' WHERE id = 57;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (57, 337, 'Disney+', 0, 1);

-- [59] The Pitt (YouTube channel: HBO Max)
UPDATE movies SET source = 'Max' WHERE id = 59;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (59, 1899, 'Max', 0, 1);

-- [66] Zootopia 2 (YouTube channel: Walt Disney Animation Studios)
UPDATE movies SET source = 'Disney+' WHERE id = 66;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (66, 337, 'Disney+', 0, 1);

-- [71] One Battle After Another (YouTube channel: HBO Max)
UPDATE movies SET source = 'Max' WHERE id = 71;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (71, 1899, 'Max', 0, 1);

-- [76] The SpongeBob Movie: Search for SquarePants (YouTube channel: Paramount Pictures UK)
UPDATE movies SET source = 'Paramount+' WHERE id = 76;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (76, 531, 'Paramount+', 0, 1);

-- [81] Mission: Impossible - The Final Reckoning (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 81;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (81, 531, 'Paramount+', 0, 1);

-- [91] The Daily Life of the Immortal King (YouTube channel: Netflix Anime)
UPDATE movies SET source = 'Netflix' WHERE id = 91;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (91, 8, 'Netflix', 0, 1);

-- [100] Game of Thrones (YouTube channel: GameofThrones)
UPDATE movies SET source = 'Max' WHERE id = 100;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (100, 1899, 'Max', 0, 1);

-- [109] Mission: Impossible 8 (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 109;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (109, 531, 'Paramount+', 0, 1);

-- [113] Cosmic Princess Kaguya! (YouTube channel: Netflix Anime)
UPDATE movies SET source = 'Netflix' WHERE id = 113;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (113, 8, 'Netflix', 0, 1);

-- [115] Finding Her Edge (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 115;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (115, 8, 'Netflix', 0, 1);

-- [116] The Rip (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 116;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (116, 8, 'Netflix', 0, 1);

-- [118] Star Trek: Starfleet Academy (YouTube channel: Paramount Plus)
UPDATE movies SET source = 'Paramount+' WHERE id = 118;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (118, 531, 'Paramount+', 0, 1);

-- [119] From the Ashes: The Pit (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 119;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (119, 8, 'Netflix', 0, 1);

-- [121] House of the Dragon Season 3 (YouTube channel: HBO Max)
UPDATE movies SET source = 'Max' WHERE id = 121;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (121, 1899, 'Max', 0, 1);

-- [127] Pluribus (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 127;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (127, 350, 'Apple TV+', 0, 1);

-- [128] F1 (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 128;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (128, 350, 'Apple TV+', 0, 1);

-- [129] Frankenstein (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 129;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (129, 8, 'Netflix', 0, 1);

-- [130] Train Dreams (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 130;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (130, 8, 'Netflix', 0, 1);

-- [131] The Big Fake (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 131;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (131, 8, 'Netflix', 0, 1);

-- [152] Sonic the Hedgehog 3 (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 152;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (152, 531, 'Paramount+', 0, 1);

-- [153] Skeleton Crew (YouTube channel: Star Wars)
UPDATE movies SET source = 'Disney+' WHERE id = 153;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (153, 337, 'Disney+', 0, 1);

-- [158] A Quiet Place: Day One (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 158;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (158, 531, 'Paramount+', 0, 1);

-- [167] Frieren: Beyond Journey''s End (YouTube channel: Netflix Anime)
UPDATE movies SET source = 'Netflix' WHERE id = 167;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (167, 8, 'Netflix', 0, 1);

-- [168] Hell''s Paradise (YouTube channel: Crunchyroll Dubs)
UPDATE movies SET source = 'Crunchyroll' WHERE id = 168;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (168, 283, 'Crunchyroll', 0, 1);

-- [172] Shrinking (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 172;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (172, 350, 'Apple TV+', 0, 1);

-- [173] Hijack (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 173;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (173, 350, 'Apple TV+', 0, 1);

-- [174] Drops of God (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 174;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (174, 350, 'Apple TV+', 0, 1);

-- [184] The Little Mermaid (YouTube channel: Disney)
UPDATE movies SET source = 'Disney+' WHERE id = 184;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (184, 337, 'Disney+', 0, 1);

-- [190] Wish (YouTube channel: Walt Disney Animation Studios)
UPDATE movies SET source = 'Disney+' WHERE id = 190;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (190, 337, 'Disney+', 0, 1);

-- [195] Glass Onion: A Knives Out Mystery (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 195;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (195, 8, 'Netflix', 0, 1);

-- [198] Smile (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 198;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (198, 531, 'Paramount+', 0, 1);

-- [203] Invincible (YouTube channel: Prime Video)
UPDATE movies SET source = 'Prime Video' WHERE id = 203;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (203, 119, 'Prime Video', 0, 1);

-- [206] Loki (YouTube channel: Marvel Entertainment)
UPDATE movies SET source = 'Disney+' WHERE id = 206;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (206, 337, 'Disney+', 0, 1);

-- [207] WandaVision (YouTube channel: Marvel Entertainment)
UPDATE movies SET source = 'Disney+' WHERE id = 207;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (207, 337, 'Disney+', 0, 1);

-- [213] A Quiet Place Part II (YouTube channel: Paramount Pictures)
UPDATE movies SET source = 'Paramount+' WHERE id = 213;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (213, 531, 'Paramount+', 0, 1);

-- [215] Encanto (YouTube channel: Walt Disney Animation Studios)
UPDATE movies SET source = 'Disney+' WHERE id = 215;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (215, 337, 'Disney+', 0, 1);

-- [216] Don''t Look Up (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 216;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (216, 8, 'Netflix', 0, 1);

-- [221] Ted Lasso (YouTube channel: Apple TV)
UPDATE movies SET source = 'Apple TV+' WHERE id = 221;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (221, 350, 'Apple TV+', 0, 1);

-- [222] JUJUTSU KAISEN (YouTube channel: Crunchyroll)
UPDATE movies SET source = 'Crunchyroll' WHERE id = 222;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (222, 283, 'Crunchyroll', 0, 1);

-- [224] Bridgerton (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 224;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (224, 8, 'Netflix', 0, 1);

-- [229] Chernobyl (YouTube channel: HBO)
UPDATE movies SET source = 'Max' WHERE id = 229;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (229, 1899, 'Max', 0, 1);

-- [237] The Witcher (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 237;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (237, 8, 'Netflix', 0, 1);

-- [242] The Lion King (YouTube channel: Disney)
UPDATE movies SET source = 'Disney+' WHERE id = 242;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (242, 337, 'Disney+', 0, 1);

-- [250] Dark (YouTube channel: ONE Media)
UPDATE movies SET source = 'Netflix' WHERE id = 250;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (250, 8, 'Netflix', 0, 1);

-- [251] Ozark (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 251;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (251, 8, 'Netflix', 0, 1);

-- [252] Fleabag (YouTube channel: Prime Video)
UPDATE movies SET source = 'Prime Video' WHERE id = 252;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (252, 119, 'Prime Video', 0, 1);

-- [254] The Crown (YouTube channel: Netflix)
UPDATE movies SET source = 'Netflix' WHERE id = 254;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (254, 8, 'Netflix', 0, 1);

-- [257] Mad Max: Fury Road (YouTube channel: Warner Bros.)
UPDATE movies SET source = 'Max' WHERE id = 257;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (257, 1899, 'Max', 0, 1);

-- [279] The Simpsons (YouTube channel: Disney Plus)
UPDATE movies SET source = 'Disney+' WHERE id = 279;
INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES (279, 337, 'Disney+', 0, 1);

