<!-- 02487d66-1131-4121-880c-7f91317743e3 1db1be63-7dd2-477a-bf5f-9faa827bbf6d -->
# Poker Log Cleaner Improvement Plan

## Overview

Enhance `1Aclean_poker_log.py` with improved cleaning operations, better configurability, validation, and adherence to project naming conventions.

## Current Cleaning Operations Analysis

### 1. Username Cleaning

- **Function:** `clean_username()`
- **Operation:** Removes session IDs using regex `r' @ [A-Za-z0-9_-]+'`
- **Transformation:** "username @ sessionid" → "username @"
- **Scope:** Applied to every cell in every row

### 2. Row Filtering

- **Function:** `clean_poker_log()` filtering logic
- **Operation:** Removes rows containing specific phrases (case-insensitive)
- **Filter Phrases:**
- "Game Config Changes"
- "requested a seat"
- "the admin"
- "The player"
- "Your hand is"
- "The game"
- **Method:** Substring matching on comma-joined row text

### 3. CSV Processing

- Reads CSV with header preservation
- Processes rows sequentially
- Writes cleaned CSV output

## Issues Identified

### 1. Naming Convention Violation

- **File:** `1Aclean_poker_log.py` (line 60, 121)
- **Issue:** Output filename doesn't follow project convention (should start with "2" for test/input or "3" for output)
- **Current:** `{base_name}_cleaned.csv`
- **Should be:** `2{base_name}_cleaned.csv` or `3{base_name}_cleaned.csv` depending on usage

### 2. Hardcoded Filter Phrases

- **File:** `1Aclean_poker_log.py` (lines 48-55)
- **Issue:** Filter phrases are hardcoded in function
- **Impact:** Cannot easily add/remove filters without code changes
- **Solution:** Make configurable via config file or command-line arguments

### 3. Filter Matching Logic

- **File:** `1Aclean_poker_log.py` (line 80)
- **Issue:** Uses comma-joined text which could cause false positives
- **Example:** Cell containing "The game" as part of a larger phrase might match
- **Solution:** More precise matching (word boundaries, regex patterns)

### 4. Limited Username Cleaning

- **File:** `1Aclean_poker_log.py` (line 32)
- **Issue:** Only handles one pattern, might miss edge cases
- **Potential issues:**
- Multiple @ symbols
- Different session ID formats
- Usernames with @ in them
- **Solution:** More robust pattern matching and validation

### 5. No Validation

- **Issue:** No validation of CSV structure, encoding, or required columns
- **Impact:** Could fail silently or produce incorrect output
- **Solution:** Add validation checks

### 6. No Debugging Options

- **Issue:** Cannot see what rows were removed for debugging
- **Solution:** Add verbose/debug mode with detailed logging

### 7. No Additional Cleaning Operations

- **Missing operations:**
- Remove empty rows
- Trim whitespace
- Normalize quotes/encoding
- Remove duplicate rows
- **Solution:** Add optional cleaning operations

## Improvement Plan

### Phase 1: Critical Fixes

#### 1. Fix Naming Convention

- **File:** `1Aclean_poker_log.py`
- **Action:** Update output filename generation to follow project convention
- **Change:** Ensure output files start with "2" (if used as input) or "3" (if final output)
- **Location:** Lines 58-60, 121

#### 2. Improve Filter Matching

- **File:** `1Aclean_poker_log.py`
- **Action:** Use word boundary matching or more precise regex patterns
- **Benefit:** Reduce false positives in row filtering
- **Implementation:** Use `\b` word boundaries or full-line pattern matching

#### 3. Add Input Validation

- **File:** `1Aclean_poker_log.py`
- **Actions:**
- Validate CSV file exists and is readable
- Check CSV has expected structure (header row)
- Validate encoding
- Check file is not empty

### Phase 2: Enhanced Cleaning Operations

#### 4. Improve Username Cleaning

- **File:** `1Aclean_poker_log.py`
- **Enhancements:**
- Handle multiple @ symbols
- Validate username format before cleaning
- Add option to remove @ entirely vs keeping " @"
- Handle edge cases (usernames with @ in name)

#### 5. Add Whitespace Cleaning

- **File:** `1Aclean_poker_log.py`
- **Action:** Add function to trim leading/trailing whitespace from cells
- **Option:** Make configurable (on/off)

#### 6. Add Empty Row Removal

- **File:** `1Aclean_poker_log.py`
- **Action:** Optionally remove completely empty rows
- **Implementation:** Check if all cells in row are empty/whitespace

#### 7. Add Duplicate Row Detection

- **File:** `1Aclean_poker_log.py`
- **Action:** Optionally remove duplicate consecutive rows
- **Use case:** Some logs might have duplicate entries

### Phase 3: Configurability

#### 8. Make Filter Phrases Configurable

- **File:** `1Aclean_poker_log.py`
- **Options:**
- Command-line argument: `--filter-phrase` (repeatable)
- Config file: `filters.json` or `filters.txt`
- Default: Keep current hardcoded list
- **Implementation:** Load filters from config, merge with defaults

#### 9. Add Cleaning Options Flags

- **File:** `1Aclean_poker_log.py`
- **Flags:**
- `--no-username-clean` - Skip username cleaning
- `--no-filter-rows` - Skip row filtering
- `--trim-whitespace` - Enable whitespace trimming
- `--remove-empty` - Remove empty rows
- `--remove-duplicates` - Remove duplicate rows

#### 10. Add Verbose/Debug Mode

- **File:** `1Aclean_poker_log.py`
- **Action:** Add `--verbose` or `--debug` flag
- **Output:**
- Show which rows were removed and why
- Show statistics per filter phrase
- Show username cleaning examples
- Write removed rows to separate file (optional)

### Phase 4: Code Quality

#### 11. Improve Error Handling

- **File:** `1Aclean_poker_log.py`
- **Actions:**
- Better error messages with context
- Handle encoding errors gracefully
- Validate file permissions
- Handle malformed CSV rows

#### 12. Add Type Hints

- **File:** `1Aclean_poker_log.py`
- **Action:** Add type hints to all functions
- **Benefit:** Better IDE support and documentation

#### 13. Improve Documentation

- **File:** `1Aclean_poker_log.py`
- **Actions:**
- Add module-level docstring with examples
- Document all cleaning operations
- Add usage examples
- Document filter phrase format

#### 14. Extract Constants

- **File:** `1Aclean_poker_log.py`
- **Action:** Move filter phrases to module-level constants
- **Benefit:** Easier to modify and test

### 

## Implementation Priority

**High Priority:**

- Fix naming convention (Item 1)
- Improve filter matching (Item 2)
- Add input validation (Item 3)

**Medium Priority:**

- Make filters configurable (Item 8)
- Add cleaning options (Item 9)
- Improve error handling (Item 11)

**Low Priority:**

- Additional cleaning operations (Items 5-7)

## Success Metrics

- Output files follow naming convention
- Configurable filter phrases
- More accurate filtering (fewer false positives)
- Better error messages and validation
- Improved documentation
- Maintainability score target: 8-9/10

### To-dos

- [ ] Update output filename generation to follow project convention (start with '2' or '3')
- [ ] Use word boundary matching or precise regex patterns to reduce false positives
- [ ] Add validation for CSV file existence, structure, encoding, and non-empty file
- [ ] Enhance username cleaning to handle edge cases (multiple @, different formats)
- [ ] Add optional function to trim leading/trailing whitespace from cells
- [ ] Add option to remove completely empty rows
- [ ] Add option to remove duplicate consecutive rows
- [ ] Make filter phrases configurable via command-line args or config file
- [ ] Add command-line flags for toggling cleaning operations (--no-username-clean, --trim-whitespace, etc.)
- [ ] Add --verbose/--debug flag to show detailed statistics and removed rows
- [ ] Enhance error messages with context and handle encoding/permission errors gracefully
- [ ] Add type hints to all functions for better IDE support
- [ ] Add comprehensive module-level docstring with examples and usage documentation
- [ ] Move filter phrases to module-level constants for easier modification
- [ ] Generate detailed statistics report (rows removed per phrase, usernames cleaned, etc.)
- [ ] Add --dry-run flag to preview changes without writing output file
- [ ] Allow processing multiple CSV files or directories in batch