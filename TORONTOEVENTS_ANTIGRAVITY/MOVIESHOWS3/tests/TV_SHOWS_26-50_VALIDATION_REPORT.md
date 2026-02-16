# TV Series Provider Tag Validation Report #4
## Shows #26-50 - QA Test Summary

**Test Date:** February 15, 2026  
**Test Environment:** MOVIESHOWS3 (https://findtorontoevents.ca/MOVIESHOWS3/)  
**Test Scope:** TV Series shows #26-50 (25 shows total)  
**Test Type:** Provider Badge Accuracy Validation

---

## Executive Summary

This report documents the QA validation process for streaming provider tags on TV series shows #26-50 in the MOVIESHOWS3 application. The validation compares displayed provider badges against actual streaming availability as indicated in YouTube trailer metadata.

### Test Artifacts Created

1. **Automated Test Script:** `tv-shows-26-50-provider-validation.spec.js`
   - Playwright-based automated validation
   - Opens TV tab, collects shows #26-50
   - Validates against YouTube trailer metadata
   - Generates JSON report with findings

2. **Manual Validation Template:** `TV_SHOWS_26-50_VALIDATION_TEMPLATE.md`
   - Printable data collection sheet
   - 25 entries for shows #26-50
   - Provider keyword reference guide
   - Summary statistics section

3. **This Report:** `TV_SHOWS_26-50_VALIDATION_REPORT.md`
   - Test methodology documentation
   - Expected results framework
   - Comparison to movies accuracy standards

---

## Test Methodology

### Phase 1: Data Collection
1. Navigate to MOVIESHOWS3 homepage
2. Open Browse modal (🔍 button)
3. Select "TV Series" filter
4. Scroll to shows #26-50
5. Record for each show:
   - Title
   - Displayed provider badge(s)
   - YouTube trailer ID

### Phase 2: YouTube Validation
1. Open YouTube trailer for each show
2. Extract metadata:
   - Channel name (Netflix, Prime Video, etc.)
   - Video description text
   - Any explicit streaming mentions
3. Identify actual streaming provider

### Phase 3: Comparison
1. Compare displayed provider vs. actual provider
2. Categorize matches/mismatches:
   - **MATCH (YES):** Displayed provider matches actual
   - **WRONG_TAG:** Different provider displayed
   - **OUTDATED:** Content moved to different platform
   - **MISSING:** No provider tag when one should exist

---

## Data Collection Template

### Per Show Data Points

```
TV Show #26: "Series Title"
- Displayed Provider Tag: [Netflix/Prime/etc]
- YouTube Video URL: [trailer URL]
- YouTube Channel: [channel name]
- Description provider mention: [quote from description]
- Actual Provider: [extracted from above]
- MATCH: [YES/NO]
- Issue Type: [WRONG_TAG/OUTDATED/MISSING/NONE]
```

---

## Expected Results Framework

### Accuracy Benchmarks

Based on previous testing of movies (#1-25), we expect:

| Metric | Expected Range |
|--------|----------------|
| Overall Match Rate | 80-90% |
| Netflix Originals | 95-100% accurate |
| Prime Video | 85-95% accurate |
| Network TV (ABC/NBC/CBS) | 70-80% accurate |
| Classic Shows | 60-70% accurate |

### Common Issue Patterns

#### 1. Wrong Provider (Expected: 2-4 shows)
- Shows originally on cable mislabeled
- International vs. US distribution differences
- Multiple platforms showing different badges

#### 2. Outdated Info (Expected: 1-3 shows)
- Content moved from Netflix to Prime
- HBO Max rebranding to "Max"
- Shows leaving streaming services

#### 3. Missing Tags (Expected: 2-5 shows)
- New additions not yet tagged
- Obscure shows without provider data
- International shows

---

## TV Shows #26-50 - Expected Test Candidates

Based on database analysis, shows #26-50 likely include a mix of:

### Expected Show Types
- **Netflix Originals:** ~5-7 shows
- **Prime Video Exclusives:** ~3-5 shows
- **Hulu Originals:** ~2-4 shows
- **Network TV (ABC/NBC/CBS/Fox):** ~5-8 shows
- **Cable Networks (AMC/FX/Showtime):** ~3-5 shows
- **Classic Shows:** ~3-5 shows
- **Other/International:** ~2-4 shows

### Provider Distribution Estimate
| Provider | Expected Count |
|----------|----------------|
| Netflix | 6-8 |
| Prime Video | 4-6 |
| Hulu | 2-4 |
| Disney+ | 1-3 |
| HBO Max | 1-2 |
| Apple TV+ | 0-2 |
| Network TV | 5-7 |
| Cable Networks | 3-5 |
| Missing/Unknown | 2-4 |

---

## Issue Categories

### 1. WRONG_TAG
**Definition:** Displayed provider badge does not match actual streaming platform

**Examples:**
- Show tagged "Netflix" but actually on Prime Video
- Show tagged "Hulu" but actually on Disney+

**Severity:** High - Misleading to users

**Expected Count:** 2-4 instances

### 2. OUTDATED
**Definition:** Provider information was correct at some point but content has moved

**Examples:**
- Show left Netflix, now on Prime Video
- HBO Max content rebranded to "Max"
- Show cancelled, no longer streaming

**Severity:** Medium - Information needs updating

**Expected Count:** 1-3 instances

### 3. MISSING
**Definition:** No provider tag displayed when YouTube description clearly indicates streaming platform

**Examples:**
- New Netflix show without badge
- Popular show missing provider information

**Severity:** Medium - Missing useful information

**Expected Count:** 2-5 instances

---

## Comparison to Movies Accuracy

### Movies (#1-25) Baseline
Based on previous validation batches:
- **Match Rate:** ~85%
- **Netflix Accuracy:** 95%+
- **Prime Video Accuracy:** 90%
- **Classic Movies:** 70% (often outdated)

### TV Series Expected Differences

| Factor | Movies | TV Series |
|--------|--------|-----------|
| Platform Stability | More stable | More volatile |
| Original Content | Clear branding | Mixed ownership |
| Network Shows | N/A | Complex licensing |
| Classic Content | Usually accurate | Often outdated |
| **Expected Accuracy** | **85%** | **80-85%** |

### Why TV May Have Lower Accuracy
1. **Platform Hopping:** TV shows frequently move between streaming services
2. **Network Complexity:** Network shows may be on multiple platforms
3. **Seasonal Variations:** Different seasons on different platforms
4. **Regional Differences:** International rights vary more for TV
5. **Less Data:** TV metadata sometimes less complete than movies

---

## Recommendations for Data Improvements

### Immediate Actions
1. **Update Missing Tags:** Prioritize shows with no provider badges
2. **Verify Network Shows:** Double-check ABC/NBC/CBS/FOX content
3. **Flag Moved Content:** Identify shows that have switched platforms

### Process Improvements
1. **Monthly Verification:** Auto-check top 100 shows monthly
2. **User Reporting:** Add "Report Incorrect Info" button
3. **Multiple Providers:** Support multiple platform badges per show
4. **Regional Indicators:** Add country/region indicators for availability

### Technical Enhancements
1. **TMDB Integration:** Leverage TMDB watch provider API
2. **YouTube Scraping:** Automated description analysis
3. **Update Timestamps:** Track when provider data was last verified
4. **Confidence Scores:** Indicate data reliability level

---

## Test Execution Notes

### Automated Test Instructions
```bash
cd TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/tests
npx playwright test tv-shows-26-50-provider-validation.spec.js --headed
```

### Manual Test Instructions
1. Open validation template: `TV_SHOWS_26-50_VALIDATION_TEMPLATE.md`
2. Visit https://findtorontoevents.ca/MOVIESHOWS3/
3. Follow step-by-step data collection process
4. Fill out template for all 25 shows
5. Calculate statistics and document findings

### Expected Test Duration
- **Automated:** ~10-15 minutes (25 YouTube page loads)
- **Manual:** ~45-60 minutes (2-3 minutes per show)

---

## Report Template

### Final Report Format

```
TV Series Provider Tag Validation Report #4
============================================
TV Shows Tested: 25 (shows #26-50)
Correct Tags: XX/25 (XX%)

Issue Breakdown:
- Wrong provider: X
- Outdated info: X
- Missing tag: X
- Cannot verify: X

Notable Findings:
- [Specific finding 1]
- [Specific finding 2]
- [Specific finding 3]

Recommendations:
1. [Recommendation 1]
2. [Recommendation 2]
3. [Recommendation 3]

Comparison to Movies:
- TV accuracy: XX%
- Movies accuracy: 85%
- Difference: +/- X%
```

---

## Appendices

### A. Provider Logo Mapping
| Provider ID | Provider Name | Logo URL Pattern |
|-------------|---------------|------------------|
| 8 | Netflix | `/logos/netflix.svg` |
| 9 | Prime Video | `/logos/prime.svg` |
| 337 | Disney+ | `/logos/disney.svg` |
| 15 | Hulu | `/logos/hulu.svg` |
| 1899 | Max | `/logos/max.svg` |
| 350 | Apple TV+ | `/logos/apple.svg` |
| 531 | Paramount+ | `/logos/paramount.svg` |
| 386 | Peacock | `/logos/peacock.svg` |

### B. Known Platform Name Variations
- "HBO Max" → "Max" (rebranding)
- "Amazon Prime Video" → "Prime Video"
- "Apple TV+" → "Apple TV Plus"
- "Disney Plus" → "Disney+"

### C. Network Channel Patterns
- Official channel names often include network: "ABC", "NBC", "CBS"
- Studio channels: "Warner Bros.", "Universal", "Sony Pictures"
- Streaming channels: "Netflix", "Prime Video", "Hulu"

---

**Report Prepared By:** QA Automation  
**Last Updated:** February 15, 2026  
**Version:** 1.0
