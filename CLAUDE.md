# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a poker hand parser that processes PokerNow.club CSV logs to extract and analyze hand history data. The parser implements a multi-phase architecture: raw data collection, hand-level metadata extraction, and player-level data building with enrichment.

## File Naming Convention (CRITICAL)

This project enforces a strict numerical prefix convention:

- **`1` prefix**: Source code files (`.py` scripts)
  - Example: [1PokerHandParser.py](1PokerHandParser.py) (the ONLY active parser)

- **`2` prefix**: Test/input data files
  - Example: `2poker_now_log_test.csv` (DEFAULT input if none specified)

- **`3` prefix**: Generated output files (TXT, CSV, JSON)
  - Example: `3poker_analysis_raw.txt`, `3poker_analysis_structure.txt`
  - **When writing code that generates output files, ALWAYS prefix filenames with `3`**

## How to Run

```bash
# Use default input file (2poker_now_log_test.csv)
python 1PokerHandParser.py

# Specify custom input file
python 1PokerHandParser.py 2my_poker_log.csv

# Specify custom input and output files
python 1PokerHandParser.py 2my_poker_log.csv 3my_output.csv

# Extract hole cards for specific player
python 1PokerHandParser.py --username Eleven

# Combine options
python 1PokerHandParser.py 2my_log.csv --username jos
```

## Architecture: Multi-Phase Pipeline

The parser follows a three-phase architecture with clear separation of concerns:

### Phase 1: Raw Data Collection (`parse_hands_from_csv`)

- Reads CSV in reverse chronological order (PokerNow format)
- Cleans usernames: `"player @ abc123"` → `"player @"`
- Filters clutter lines using `FILTER_PHRASES`
- Extracts hand boundaries between `-- ending hand #X` and `-- starting hand #X`
- Splits hands into street-based action arrays via `split_hand_by_streets()`
- **Output**: `all_hands_raw` - List of dicts containing `raw_lines`, `preflop`, `flop`, `turn`, `river`, `other`

### Phase 2: Structure Building (`build_complete_hands_data`)

**Phase 2.1: Level 2 Metadata (Hand-Level)**

Extracts hand-level data using `build_level_2_metadata()`:
- `hand_number`, `table_size`, `dealer`
- `small_blind_amount`, `big_blind_amount`
- `hole_cards` - Hero's cards (if `--username` provided)
- `all_in` - Status: `'N/A'`, `'yes'`, `'ran twice'`, `'not ran twice'`

**Phase 2.2: Level 3 Player Skeleton (Player-Level)**

Builds initial player data via `build_level_3_player_skeleton()`:
- `position_number`, `starting_stack`, `position` (initially `'Unknown'`)
- `hole_cards` - Cards shown at showdown (parsed from `"Player @" shows a X, Y.` lines)
- `all_in_type`, `went_all_in`, `initiated_all_in` (initialized as `None`/`False`)
- `showed_hand` - Boolean indicating if player showed cards

**Phase 2.3: Level 3 Enrichment (Calculated Fields)**

1. **Position Assignment** (`enrich_level_3_positions`):
   - Determines first player to act after big blind
   - Assigns position labels from `POSITIONS_MAP` based on table size
   - Updates `position` field (BTN, SB, BB, UTG, MP, CO, HJ, LJ, etc.)

2. **All-in Classification** (`enrich_level_3_all_in_types`):
   - Calls `classify_all_in_type()` to track action sequences
   - Classifies as: `'initiator all in'`, `'calling all in'`, `'re-shove all in'`, `'forced all in'`
   - Adds `'desperate'` prefix if `starting_stack <= 15 * big_blind`
   - Updates `all_in_type`, `went_all_in`, `initiated_all_in` fields

### Phase 3: Stat Collection (FUTURE - Not Implemented)

This phase will parse action sequences to calculate per-player statistics:
- VPIP (Voluntarily Put money In Pot)
- PFR (Pre-Flop Raise)
- Aggression Factor: `(Bets + Raises) / Calls`
- Action counts per street
- Pot investment and win/loss tracking

**Integration point** (currently commented out in README):
```python
# After Phase 2.3, before storing in hands_data:
hand_dict = {**level_2_data, 'players': players}
# hand_dict = collect_hand_stats(hand_dict, hand_lines)  # FUTURE
hands_data[hand_number] = hand_dict
```

## Code Organization

The codebase uses clearly labeled function categories:

**Utility Functions** (used across all levels):
- `clean_username()` - Remove session IDs
- `should_filter_line()` - Check for clutter phrases
- `parse_hole_cards()` - Extract cards from "Your hand is" line
- `parse_showdown_cards()` - Extract showdown cards
- `split_hand_by_streets()` - Split hand into preflop/flop/turn/river/other arrays

**Level 2 Functions** (hand-level metadata):
- `extract_level_2_dealer()`, `extract_level_2_blinds()`, `extract_level_2_all_in_status()`, `extract_level_2_showdown_cards()`
- `build_level_2_metadata()` - **Orchestrator** for all Level 2 extraction

**Level 3 Functions** (player-level data):
- `build_level_3_player_skeleton()` - Initialize player data
- `enrich_level_3_positions()` - Assign position labels
- `enrich_level_3_all_in_types()` - Classify all-in types
- `classify_all_in_type()` - Helper for all-in classification

**Export Functions**:
- `export_all_hands_raw_to_txt()` - Raw chronological lines with street breakdowns
- `export_hands_data_to_txt()` - Complete structured dictionary
- `export_to_csv()` - CSV export (currently minimal implementation)

## Data Structure

```python
hands_data = {
    100: {
        # LEVEL 2: Hand-level metadata
        'hand_number': 100,
        'table_size': 5,
        'username': 'Eleven',
        'hole_cards': ['A♠', 'K♦'],  # Hero's cards (if username provided)
        'small_blind_amount': 0.25,
        'big_blind_amount': 0.50,
        'dealer': 'Yuumi',
        'all_in': 'yes',

        # LEVEL 3: Player-level data
        'players': {
            'Yuumi': {
                'position_number': 2,
                'starting_stack': 118.94,
                'position': 'BTN',  # Enriched
                'hole_cards': ['10♣', 'K♠'],  # Shown at showdown
                'all_in_type': 'initiator all in',  # Enriched
                'went_all_in': True,
                'initiated_all_in': True,
                'showed_hand': True
            }
        }
    }
}
```

## Important Patterns

**Compiled Regex Patterns** (defined at module level):
- `HAND_NUMBER_PATTERN` - Extract hand numbers
- `PLAYER_STACK_PATTERN` - Parse player stacks line
- `HOLE_CARDS_PATTERN` - Extract hole cards from "Your hand is" line
- `SHOWDOWN_PATTERN` - Parse showdown reveals
- `BLIND_POST_PATTERN` - Extract blind posts
- `DEALER_PATTERN` - Extract dealer name

**Position Maps** (`POSITIONS_MAP`):
- Maps table size (2-10) to position label arrays
- Action order determines position assignment
- Example: 6-max = `['UTG', 'BTN', 'SB', 'BB', 'MP', 'CO']`

## Street-Based Action Splitting

The `split_hand_by_streets()` function organizes lines into:
- **`'other'`**: Hand setup (starting hand, stacks, blind posts) and post-action (showdown, collection)
- **`'preflop'`**: Actions after "posts a big blind" until "Flop:" line
- **`'flop'`**: Actions between "Flop:" and "Turn:" markers
- **`'turn'`**: Actions between "Turn:" and "River:" markers
- **`'river'`**: Actions after "River:" until showdown/collection lines

Transitions back to `'other'` when:
- "Uncalled bet of" appears
- "Remaining players decide whether to run it twice" appears
- Showdown pattern matches (`SHOWDOWN_PATTERN`)

## Key Implementation Notes

- **Single active script**: Only [1PokerHandParser.py](1PokerHandParser.py) is in use
- **No preprocessing required**: Cleaning is integrated into the main parser
- **Type hints**: Full type annotations throughout
- **Defensive coding**: Output files automatically enforce `3` prefix
- **UTF-8 output**: `sys.stdout` wrapped to support card symbols (♠, ♥, ♦, ♣)
- **Modular design**: Each function is clearly labeled by level (Utility/Level 2/Level 3)

## Future Enhancements

The architecture is designed to accommodate:

1. **Phase 3: Stat Collection** (priority)
   - Parse action sequences to calculate VPIP, PFR, aggression
   - Track per-street action counts and pot investment
   - Calculate win/loss amounts

2. **Enhanced Level 2 Enrichment**
   - Total pot size, hand complexity metrics
   - Winner detection and hand type extraction
   - Run-it-twice analysis

3. **Enhanced Level 3 Enrichment**
   - Detailed per-street action tracking
   - Position-relative statistics
   - 3-bet/4-bet identification

4. **Export & Analysis**
   - Full CSV export with player statistics
   - Session-level aggregation
   - Graph generation and HUD stat output
