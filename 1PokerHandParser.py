#!/usr/bin/env python3
""" 
Poker Hand Parser - MAIN SCRIPT (ONLY ACTIVE PARSER)

This is the ONLY poker parser script in use. All other parser scripts have been removed.

Parses PokerNow CSV logs with integrated cleaning:
- Removes session IDs from usernames
- Filters out clutter lines
- Stores hands as chronological line arrays
- Exports structured data dictionary

Default Input: 2poker_now_log_test.csv

Usage:
    python 1PokerHandParser.py [csv_file] [output_csv] [--username USERNAME]
    
    If no arguments provided, uses default input file: 2poker_now_log_test.csv
    
Examples:
    python 1PokerHandParser.py                              # Uses default: 2poker_now_log_test.csv
    python 1PokerHandParser.py 2my_log.csv                  # Custom input file
    python 1PokerHandParser.py 2my_log.csv 3my_output.csv  # Custom input and output
    python 1PokerHandParser.py --username Eleven            # Extract hole cards for "Eleven"
    python 1PokerHandParser.py 2my_log.csv --username jos   # Custom file + username
""" 

import csv
import pprint
import re
import statistics
from typing import Any, Dict, List, Optional, Tuple

# Default input/output files
DEFAULT_INPUT_FILE = '2poker_now_log_test.csv'  # Default CSV to ingest
DEFAULT_OUTPUT_FILE = '3poker_analysis.csv'
DEFAULT_TXT_OUTPUT = '3hands_data_output.txt'
DEFAULT_USERNAME = None  # No default username (optional parameter)

# Default values for player data
DEFAULT_POSITION = 'Unknown'

# All-in thresholds
DESPERATE_STACK_BB_THRESHOLD = 15.0  # Stacks <= 15 BB are considered desperate

# Poker log markers
STARTING_HAND_MARKER = '-- starting hand #'
ENDING_HAND_MARKER = '-- ending hand #'
PLAYER_STACKS_MARKER = 'Player stacks:'

# Phrases to filter out (case-insensitive) - EXCLUDING "Your hand is" for hole card extraction
FILTER_PHRASES = [
    "Game Config Changes",
    "requested a seat",
    "the admin",
    "The player",
    "The game"
]

# Compiled regular expressions
HAND_NUMBER_PATTERN = re.compile(r'-- (?:starting|ending) hand #(\d+)')
PLAYER_STACK_PATTERN = re.compile(r'#(\d+)\s+"(.+?)"\s+\(([\d.]+)\)')
HOLE_CARDS_PATTERN = re.compile(r'^Your hand is (.+)$')  # Pattern to extract hole cards
SHOWDOWN_PATTERN = re.compile(r'^"(.+?)" shows a (.+)\.$')  # Pattern for "Player @" shows a 10♣, K♠.
BLIND_POST_PATTERN = re.compile(r'^"(.+?)"\s+posts a (small|big) blind of ([\d.]+)')  # Blind posting
DEALER_PATTERN = re.compile(r'\(dealer: "(.+?)"\)')  # Dealer name within starting hand line

POSITIONS_MAP = {
    2: ['BTN/SB', 'BB'],
    3: ['SB', 'BB', 'BTN'],
    4: ['UTG', 'BTN', 'SB', 'BB'],
    5: ['UTG', 'BTN', 'SB', 'BB', 'CO'],
    6: ['UTG', 'BTN', 'SB', 'BB', 'MP', 'CO'],
    7: ['UTG', 'UTG+1', 'BTN', 'SB', 'BB', 'MP', 'CO'],
    8: ['UTG', 'UTG+1', 'UTG+2', 'BTN', 'SB', 'BB', 'MP', 'CO'],
    9: ['UTG', 'UTG+1', 'UTG+2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB'],
    10: ['UTG', 'UTG+1', 'UTG+2', 'UTG+3', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB']
}


# ============================================================================
# UTILITY FUNCTIONS - Used by both Level 2 and Level 3
# ============================================================================

def clean_username(text: str) -> str:
    """
    Utility: Remove session IDs from usernames.
    Converts "username @ sessionid" to "username @".
    
    Args:
        text: Text containing potential username @ sessionid patterns
    
    Returns:
        Text with session IDs removed
    """
    # Replace "username @ sessionid" with "username @"
    # Pattern matches: space @ space followed by alphanumeric/underscore/hyphen characters
    return re.sub(r' @ [A-Za-z0-9_-]+', ' @', text)


def is_desperate_stack(stack: float, big_blind: float) -> bool:
    """
    Utility: Check if a stack size is considered desperate.

    A stack is desperate if it's <= DESPERATE_STACK_BB_THRESHOLD * big_blind.

    Args:
        stack: Player's stack size in dollars
        big_blind: Big blind amount in dollars

    Returns:
        True if stack is desperate, False otherwise
    """
    return big_blind > 0 and stack <= (DESPERATE_STACK_BB_THRESHOLD * big_blind)


def create_all_in_type_stats() -> Dict[str, float]:
    """
    Utility: Create empty all-in type statistics dictionary.

    Returns:
        Dictionary with initialized counters for all-in type tracking
    """
    return {
        'wins': 0,
        'total': 0,
        'bb_won': 0.0,
        'risk': 0.0,
        'bb_risk': 0.0,
        'bb_total': 0.0,
        'bb_won_per_risk': 0.0
    }


def ensure_output_prefix(filename: str) -> str:
    """
    Utility: Ensure filename starts with '3' prefix per naming convention.

    Args:
        filename: Output filename to normalize

    Returns:
        Filename with '3' prefix
    """
    if not filename.startswith('3'):
        return '3' + filename.lstrip('1234567890')
    return filename


def should_filter_line(line: str) -> bool:
    """
    Utility: Check if a line should be filtered out based on clutter phrases.
    
    Args:
        line: The line to check
    
    Returns:
        True if line should be filtered out, False otherwise
    """
    line_lower = line.lower()
    return any(phrase.lower() in line_lower for phrase in FILTER_PHRASES)


def parse_hole_cards(line: str) -> Optional[List[str]]:
    """
    Utility: Extract hole cards from "Your hand is" line.
    
    Args:
        line: Line containing hole cards (e.g., "Your hand is A♠, K♦")
    
    Returns:
        List of two cards [card1, card2] or None if no match
        Example: ["A♠", "K♦"]
    """
    match = HOLE_CARDS_PATTERN.search(line)
    if match:
        cards_str = match.group(1).strip()
        # Split by comma and clean up whitespace
        cards = [card.strip() for card in cards_str.split(',')]
        if len(cards) == 2:
            return cards
    return None


def parse_showdown_cards(line: str) -> Optional[Dict[str, Any]]:
    """
    Utility: Extract cards shown at showdown by any player.
    
    Args:
        line: Line containing showdown (e.g., '"Eleven @" shows a 10♣, K♠.')
    
    Returns:
        Dict with player name and cards, or None if no match
        Example: {'player': 'Eleven @', 'cards': ['10♣', 'K♠']}
    """
    match = SHOWDOWN_PATTERN.search(line)
    if match:
        player_name = match.group(1).strip()
        cards_str = match.group(2).strip()
        # Split by comma and clean up whitespace
        cards = [card.strip() for card in cards_str.split(',')]
        if len(cards) == 2:
            return {'player': player_name, 'cards': cards}
    return None


def split_hand_by_streets(hand_lines: List[str]) -> Dict[str, List[str]]:
    """
    Utility: Split hand lines into street-based action arrays.
    
    Args:
        hand_lines: List of chronological lines from a single hand
    
    Returns:
        Dict with keys: 'preflop', 'flop', 'turn', 'river', 'other'
        Each contains list of action lines for that street
        'other' contains hand setup (starting hand, stacks, blinds posts) and 
        post-action lines (showdown, collection, etc.)
    
    Logic:
        - Lines before "posts a small blind" go to 'other' (hand setup)
        - Preflop starts at "posts a small blind" line (includes SB and BB posts)
        - Flop starts at "Flop:  [...]" line
        - Turn starts at "Turn: ..." line
        - River starts at "River: ..." line
        - Other resumes when "Uncalled bet", "run it twice", or showdown appears
        - All lines not in a street category go to 'other'
    """
    preflop = []
    flop = []
    turn = []
    river = []
    other = []
    
    current_street = 'other'  # Start with 'other' for hand setup lines
    
    for line in hand_lines:
        # Check if we should switch to 'other' section (post-action lines)
        if current_street not in ['other', None]:
            if ('Uncalled bet of' in line or 
                'Remaining players decide whether to run it twice' in line or 
                SHOWDOWN_PATTERN.match(line)):
                current_street = 'other'
                other.append(line)
                continue
        
        # If we're in 'other', add everything
        if current_street == 'other':
            # Check if we should transition from 'other' to 'preflop'
            if 'posts a small blind' in line:
                preflop.append(line)  # Include the small blind post in 'preflop'
                current_street = 'preflop'
                continue
            else:
                other.append(line)
                continue
        
        # Check for street markers
        if line.startswith('Flop:'):
            current_street = 'flop'
            continue  # Don't include the "Flop: [...]" line itself
        elif line.startswith('Turn:'):
            current_street = 'turn'
            continue  # Don't include the "Turn: ..." line itself
        elif line.startswith('River:'):
            current_street = 'river'
            continue  # Don't include the "River: ..." line itself
        
        # Add line to current street
        if current_street == 'preflop':
            preflop.append(line)
        elif current_street == 'flop':
            flop.append(line)
        elif current_street == 'turn':
            turn.append(line)
        elif current_street == 'river':
            river.append(line)
    
    return {
        'preflop': preflop,
        'flop': flop,
        'turn': turn,
        'river': river,
        'other': other
    }


def parse_hands_from_csv(csv_file: str) -> List[Dict]:
    """
    Parse all hands from a cleaned PokerNow CSV log file.

    Args:
        csv_file: Path to cleaned CSV file

    Returns:
        List of raw hand dictionaries with chronological lines and street breakdowns
    """
    all_hands_raw = []
    current_hand_lines = []
    in_hand = False
    current_hand_num = None
    
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                next(reader)  # Skip header
            except StopIteration:
                return all_hands_raw
            
            for row in reader:
                if not row:
                    continue
                
                line = row[0]
                
                # Clean username (remove session IDs)
                line = clean_username(line)
                
                # Log is in reverse chronological order (bottom to top)
                # Collect lines from "-- ending hand #X" to "-- starting hand #X"
                
                if ENDING_HAND_MARKER in line and not in_hand:
                    match = HAND_NUMBER_PATTERN.search(line)
                    if match:
                        current_hand_num = int(match.group(1))
                        in_hand = True
                        current_hand_lines = []
                
                elif in_hand:
                    # Filter out clutter lines before adding to hand
                    if should_filter_line(line):
                        continue
                    
                    current_hand_lines.append(line)
                    
                    if STARTING_HAND_MARKER in line:
                        match = HAND_NUMBER_PATTERN.search(line)
                        if match and int(match.group(1)) == current_hand_num:
                            # Reverse to chronological order for this hand
                            hand_lines_chrono = list(reversed(current_hand_lines))
                            
                            # Split hand into street-based actions
                            street_actions = split_hand_by_streets(hand_lines_chrono)
                            
                            # Store structured hand data
                            all_hands_raw.append({
                                'raw_lines': hand_lines_chrono,
                                **street_actions  # Unpacks preflop, flop, turn, river
                            })
                            
                            in_hand = False
                            current_hand_lines = []
                            current_hand_num = None
    except FileNotFoundError:
        print(f"Error: File '{csv_file}' not found.")
    except OSError as exc:
        print(f"Error reading file '{csv_file}': {exc}")
    
    # Note: all_hands_raw is already in chronological order (reversed during processing)

    return all_hands_raw


# ============================================================================
# LEVEL 2 FUNCTIONS - Build hand-level metadata
# ============================================================================

def extract_level_2_dealer(line: str) -> Optional[str]:
    """LEVEL 2 Helper: Extract dealer from starting hand line."""
    if STARTING_HAND_MARKER in line:
        dealer_match = DEALER_PATTERN.search(line)
        if dealer_match:
            return dealer_match.group(1)
    return None


def extract_level_2_blinds(hand_lines: List[str]) -> Tuple[Optional[float], Optional[float]]:
    """LEVEL 2 Helper: Extract small and big blind amounts."""
    small_blind_amount = None
    big_blind_amount = None
    
    for line in hand_lines:
        blind_match = BLIND_POST_PATTERN.search(line)
        if blind_match:
            blind_type = blind_match.group(2)
            blind_amount = float(blind_match.group(3))
            if blind_type == 'small' and small_blind_amount is None:
                small_blind_amount = blind_amount
            elif blind_type == 'big' and big_blind_amount is None:
                big_blind_amount = blind_amount
    
    return small_blind_amount, big_blind_amount


def extract_level_2_all_in_status(hand_lines: List[str]) -> str:
    """LEVEL 2 Helper: Determine all-in status (N/A, yes, ran twice, not ran twice)."""
    all_in_status = 'N/A'
    
    for line in hand_lines:
        if 'all in' in line.lower():
            if all_in_status == 'N/A':
                all_in_status = 'yes'
        
        if 'All players in hand choose to run it twice' in line:
            all_in_status = 'ran twice'
        elif 'Some players chose not to run it twice' in line:
            all_in_status = 'not ran twice'
    
    return all_in_status


def extract_level_2_showdown_cards(hand_lines: List[str]) -> Dict[str, List[str]]:
    """LEVEL 2 Helper: Collect all showdown cards by player (with @ suffix)."""
    showdown_cards = {}

    for line in hand_lines:
        if ' shows a ' in line:
            showdown_data = parse_showdown_cards(line)
            if showdown_data:
                showdown_cards[showdown_data['player']] = showdown_data['cards']

    return showdown_cards


def extract_level_2_winners(hand_lines: List[str]) -> List[Dict]:
    """
    LEVEL 2 Helper: Extract winner(s) and their hand information.

    Detects two types of wins:
    1. Showdown win: "Player @" collected X.XX from pot with HandType (combination: cards)
    2. Uncalled bet: "Player @" collected X.XX from pot (no "with" clause)

    Returns:
        List of winner dicts with: username, handType, combination, amountWon
    """
    winners = []

    # Regex patterns
    # Pattern 1: Showdown win with hand type
    showdown_pattern = re.compile(
        r'"(.+?)" collected ([\d.]+) from pot with (.+?) \(combination: (.+?)\)'
    )
    # Pattern 2: Uncalled bet (no "with" clause)
    uncalled_pattern = re.compile(
        r'"(.+?)" collected ([\d.]+) from pot$'
    )

    for line in hand_lines:
        if 'collected' in line and 'from pot' in line:
            # Try showdown pattern first
            showdown_match = showdown_pattern.search(line)
            if showdown_match:
                player_name = showdown_match.group(1).replace(' @', '')
                amount_won = float(showdown_match.group(2))
                hand_type = showdown_match.group(3).strip()
                combination_str = showdown_match.group(4).strip()

                # Parse combination cards
                combination = [card.strip() for card in combination_str.split(',')]

                winners.append({
                    'username': player_name,
                    'handType': hand_type,
                    'combination': combination,
                    'amountWon': amount_won
                })
            else:
                # Try uncalled bet pattern
                uncalled_match = uncalled_pattern.search(line)
                if uncalled_match:
                    player_name = uncalled_match.group(1).replace(' @', '')
                    amount_won = float(uncalled_match.group(2))

                    winners.append({
                        'username': player_name,
                        'handType': 'Uncalled bet',
                        'combination': [],
                        'amountWon': amount_won
                    })

    return winners


def extract_level_2_uncalled_bets(hand_lines: List[str]) -> Dict[str, float]:
    """
    LEVEL 2 Helper: Extract uncalled bet amounts returned to players.

    Pattern: "Uncalled bet of X.XX returned to "Player @""

    Returns:
        Dict mapping player name to uncalled bet amount
    """
    uncalled_bets = {}
    uncalled_pattern = re.compile(r'Uncalled bet of ([\d.]+) returned to "(.+?)"')

    for line in hand_lines:
        if 'Uncalled bet' in line:
            match = uncalled_pattern.search(line)
            if match:
                amount = float(match.group(1))
                player_name = match.group(2).replace(' @', '')
                uncalled_bets[player_name] = amount

    return uncalled_bets


def build_level_2_metadata(hand_lines: List[str], username: Optional[str]) -> Optional[Dict]:
    """
    LEVEL 2: Extract all hand-level metadata from hand lines.
    
    Returns dict with: hand_number, dealer, small_blind_amount, big_blind_amount,
    all_in, hole_cards, username, table_size, player_stacks_line, showdown_cards
    """
    hand_number = None
    player_stacks_line = None
    hole_cards = None
    dealer_name = None
    
    # Extract hand number and dealer
    for line in hand_lines:
        if STARTING_HAND_MARKER in line and hand_number is None:
            match = HAND_NUMBER_PATTERN.search(line)
            if match:
                hand_number = int(match.group(1))
            dealer_name = extract_level_2_dealer(line)
        
        if PLAYER_STACKS_MARKER in line:
            player_stacks_line = line
        
        # Extract hole cards if username is provided (for "Your hand is" lines)
        if username and line.startswith('Your hand is'):
            hole_cards = parse_hole_cards(line)
    
    # Skip if required data missing
    if hand_number is None or player_stacks_line is None:
        return None
    
    # Extract other Level 2 data
    small_blind_amount, big_blind_amount = extract_level_2_blinds(hand_lines)
    all_in_status = extract_level_2_all_in_status(hand_lines)
    showdown_cards = extract_level_2_showdown_cards(hand_lines)
    winners = extract_level_2_winners(hand_lines)
    uncalled_bets = extract_level_2_uncalled_bets(hand_lines)

    # Count players for table size
    matches = PLAYER_STACK_PATTERN.findall(player_stacks_line)
    table_size = len(matches)

    return {
        'hand_number': hand_number,
        'table_size': table_size,
        'username': username,
        'hole_cards': hole_cards or [],
        'small_blind_amount': small_blind_amount if small_blind_amount is not None else 0.0,
        'big_blind_amount': big_blind_amount if big_blind_amount is not None else 0.0,
        'dealer': dealer_name.replace(' @', '') if dealer_name else DEFAULT_POSITION,
        'all_in': all_in_status,
        'winners': winners,
        'uncalled_bets': uncalled_bets,
        'player_stacks_line': player_stacks_line,  # Pass through for Level 3
        'showdown_cards': showdown_cards  # Pass through for Level 3
    }


# ============================================================================
# LEVEL 3 FUNCTIONS - Build and enrich player-level data
# ============================================================================

def classify_all_in_type(hand_lines: List[str], players: Dict[str, Dict], big_blind_amount: float,
                          street_data: Optional[Dict[str, List[str]]] = None) -> None:
    """
    LEVEL 3 Helper: Classify all-in types (initiator/calling/re-shove/other/desperate).

    Called by enrich_level_3_all_in_types().

    All-in types:
    - 'initiator all in': First to raise/bet all-in
    - 'calling all in': Calls someone else's all-in
    - 're-shove all in': Re-raises all-in after someone already raised
    - 'other all in': Edge cases (blind posts, etc.)

    Desperate prefix added when starting_stack <= 15 * big_blind

    Args:
        hand_lines: Raw lines from the hand
        players: Dict of player data
        big_blind_amount: Big blind amount
        street_data: Optional dict with 'preflop', 'flop', 'turn', 'river' arrays
    """
    if not players or not big_blind_amount:
        return

    # Process lines in chronological order
    hand_lines_chrono = list(reversed(hand_lines))

    # Track state per betting round
    current_round_has_raise = False
    current_round_raiser = None

    def reset_round():
        nonlocal current_round_has_raise, current_round_raiser
        current_round_has_raise = False
        current_round_raiser = None

    # Start fresh
    reset_round()

    # FIRST PASS: Line-by-line processing for explicit "all in" mentions
    for line in hand_lines_chrono:
        line_lower = line.lower()

        # New betting round resets aggression tracking
        if any(marker in line for marker in ['Flop:', 'Turn:', 'River:']):
            reset_round()
            continue

        # Extract player name from line
        player_match = re.search(r'"(.+?) @"', line)
        if not player_match:
            continue

        player_raw = player_match.group(1) + ' @'
        player_clean = player_raw.replace(' @', '')

        if player_clean not in players:
            continue

        # Check if this line mentions all-in
        if 'all in' not in line_lower:
            # Track raises/bets even if not all-in
            if 'raises to' in line_lower or 'bets' in line_lower:
                current_round_has_raise = True
                current_round_raiser = player_clean
            continue

        # Player went all-in - classify the type
        if players[player_clean].get('all_in_type'):
            continue  # Already classified

        # Determine base type
        is_calling_all_in = False

        # EXISTING LOGIC: Check if calls in the line
        if 'calls' in line_lower:
            is_calling_all_in = True

        if is_calling_all_in:
            all_in_type = 'calling all in'
        elif 'raises to' in line_lower or 'raises' in line_lower:
            # Check if this is a re-shove
            if current_round_has_raise and current_round_raiser and current_round_raiser != player_clean:
                all_in_type = 're-shove all in'
            else:
                all_in_type = 'initiator all in'
            # Update state
            current_round_has_raise = True
            current_round_raiser = player_clean
        elif 'bets' in line_lower:
            all_in_type = 'initiator all in'
            current_round_has_raise = True
            current_round_raiser = player_clean
        elif 'posts' in line_lower:
            all_in_type = 'other all in'
        else:
            all_in_type = 'other all in'

        # Check if desperate
        if is_desperate_stack(players[player_clean]['starting_stack'], big_blind_amount):
            all_in_type = f'desperate {all_in_type}'

        # Store in player data
        players[player_clean]['all_in_type'] = all_in_type
        players[player_clean]['went_all_in'] = True
        if 'initiator' in all_in_type or 're-shove' in all_in_type:
            players[player_clean]['initiated_all_in'] = True

    # SECOND PASS: Street-based "calling all in" detection for unclassified players
    if street_data:
        # Determine final street (where hand ended)
        final_street = None
        final_street_lines = []

        if street_data.get('river'):
            final_street = 'river'
            final_street_lines = street_data['river']
        elif street_data.get('turn'):
            final_street = 'turn'
            final_street_lines = street_data['turn']
        elif street_data.get('flop'):
            final_street = 'flop'
            final_street_lines = street_data['flop']
        elif street_data.get('preflop'):
            final_street = 'preflop'
            final_street_lines = street_data['preflop']

        if final_street and final_street_lines:
            # Check if "all in" is mentioned anywhere in the final street
            has_all_in_in_street = any('all in' in sl.lower() for sl in final_street_lines)

            if has_all_in_in_street:
                # Check each player who hasn't been classified yet
                for player_clean in players:
                    if players[player_clean].get('all_in_type'):
                        continue  # Already classified in first pass

                    player_raw = player_clean + ' @'

                    # Find player's last action in final street
                    player_last_action = None
                    for street_line in final_street_lines:
                        if f'"{player_raw}"' in street_line or f'"{player_clean} @"' in street_line:
                            player_last_action = street_line

                    # Check if last action was a call
                    if player_last_action:
                        player_last_action_lower = player_last_action.lower()

                        if 'calls' in player_last_action_lower:
                            all_in_type = 'calling all in'

                            # Check if desperate
                            if is_desperate_stack(players[player_clean]['starting_stack'], big_blind_amount):
                                all_in_type = f'desperate {all_in_type}'

                            # Store in player data
                            players[player_clean]['all_in_type'] = all_in_type
                            players[player_clean]['went_all_in'] = True
                            players[player_clean]['initiated_all_in'] = False


def build_level_3_player_skeleton(player_stacks_line: str, showdown_cards: Dict[str, List[str]]) -> Dict[str, Dict]:
    """
    LEVEL 3: Initialize all players with basic data from player stacks line.
    
    Args:
        player_stacks_line: Line containing player stacks (e.g., "Player stacks: #2 "Yuumi @" (118.94) ...")
        showdown_cards: Dict of showdown cards keyed by player name (with @ suffix)
    
    Returns:
        Dict of players with: position_number, starting_stack, position,
        hole_cards, all_in_type, went_all_in, initiated_all_in, showed_hand
    """
    players = {}
    matches = PLAYER_STACK_PATTERN.findall(player_stacks_line)
    
    for seat_num, player_name, stack in matches:
        # Clean player name by removing " @" suffix
        clean_name = player_name.replace(' @', '')
        
        # Check if this player showed cards at showdown
        player_showdown_cards = showdown_cards.get(player_name, None)
        
        players[clean_name] = {
            'position_number': int(seat_num),
            'starting_stack': float(stack),
            'position': DEFAULT_POSITION,
            'hole_cards': player_showdown_cards or [],
            'all_in_type': None,
            'went_all_in': False,
            'initiated_all_in': False,
            'showed_hand': bool(player_showdown_cards)
        }
    
    return players


def enrich_level_3_positions(players: Dict[str, Dict], hand_lines: List[str], table_size: int) -> None:
    """
    LEVEL 3 Enrichment: Assign position labels (BTN/SB/BB/UTG/etc) based on action order.
    
    Modifies players dict in-place, updating 'position' and 'position_number' fields.
    
    Args:
        players: Dict of player data to enrich
        hand_lines: Lines from the hand (reverse chronological)
        table_size: Number of players at table
    """
    position_sequence = POSITIONS_MAP.get(table_size)
    if not position_sequence:
        return
    
    hand_lines_chrono = list(reversed(hand_lines))
    after_big_blind = False
    ordered_players = []

    for line in hand_lines_chrono:
        if not after_big_blind:
            if 'posts a big blind' in line:
                after_big_blind = True
            continue

        for match in re.finditer(r'"(.+? @)"', line):
            clean_name = match.group(1).replace(' @', '')
            if clean_name in players and clean_name not in ordered_players:
                ordered_players.append(clean_name)

        if len(ordered_players) == len(players):
            break

    for idx, player_name in enumerate(ordered_players):
        if idx >= len(position_sequence):
            break
        players[player_name]['position'] = position_sequence[idx]
        players[player_name]['position_number'] = idx + 1


def enrich_level_3_all_in_types(players: Dict[str, Dict], hand_lines: List[str],
                                  all_in_status: str, big_blind_amount: float,
                                  street_data: Optional[Dict[str, List[str]]] = None) -> None:
    """
    LEVEL 3 Enrichment: Classify all-in types for players who went all-in.

    Modifies players dict in-place, updating 'all_in_type', 'went_all_in',
    'initiated_all_in' fields.

    Args:
        players: Dict of player data to enrich
        hand_lines: Lines from the hand (reverse chronological)
        all_in_status: Status from Level 2 ('N/A', 'yes', 'ran twice', 'not ran twice')
        big_blind_amount: Big blind amount from Level 2
        street_data: Optional dict with 'preflop', 'flop', 'turn', 'river' arrays
    """
    if all_in_status != 'N/A':
        classify_all_in_type(hand_lines, players, big_blind_amount or 0.0, street_data)


def build_complete_hands_data(all_hands_raw: List[Dict[str, List[str]]], username: Optional[str] = None) -> Dict[int, Dict]:
    """
    Parse all hands and build complete Level 2 (hand-level) and Level 3 (player-level) data structure.
    
    Process:
    1. PHASE 1: Build Level 2 metadata (hand-level: hand_number, blinds, dealer, all-in status, etc.)
    2. PHASE 2: Build Level 3 player skeleton (player-level: stacks, hole_cards, initial fields)
    3. PHASE 3: Enrich Level 3 data (positions, all-in types)
    
    Args:
        all_hands_raw: List of hand dicts, each with 'raw_lines', 'preflop', 'flop', 'turn', 'river'
        username: Optional username to extract hole cards for (e.g., "Eleven")
    
    Returns:
        Dict keyed by hand_number with complete structure:
        {
            hand_number: {
                'hand_number': int,
                'table_size': int,
                'username': str,
                'hole_cards': [card1, card2],  # Hero's cards
                'small_blind_amount': float,
                'big_blind_amount': float,
                'dealer': str,
                'all_in': str,  # 'N/A', 'yes', 'ran twice', 'not ran twice'
                'players': {
                    'PlayerName': {
                        'position_number': int,
                        'starting_stack': float,
                        'position': str,
                        'hole_cards': [card1, card2],  # Shown at showdown
                        'all_in_type': str or None,
                        'went_all_in': bool,
                        'initiated_all_in': bool,
                        'showed_hand': bool
                    }
                }
            }
        }
    """
    hands_data = {}
    
    for hand_dict in all_hands_raw:
        # Extract raw_lines from the dict structure
        hand_lines = hand_dict['raw_lines']
        
        # PHASE 1: Build Level 2 (hand metadata)
        level_2_data = build_level_2_metadata(hand_lines, username)
        if not level_2_data:
            continue
        
        # PHASE 2: Build Level 3 (player data skeleton)
        players = build_level_3_player_skeleton(
            level_2_data['player_stacks_line'],
            level_2_data['showdown_cards']
        )
        
        # PHASE 3: Enrich Level 3 (positions, all-ins)
        enrich_level_3_positions(players, hand_lines, level_2_data['table_size'])

        # Extract street data for all-in classification
        street_data = {
            'preflop': hand_dict.get('preflop', []),
            'flop': hand_dict.get('flop', []),
            'turn': hand_dict.get('turn', []),
            'river': hand_dict.get('river', [])
        }

        enrich_level_3_all_in_types(
            players,
            hand_lines,
            level_2_data['all_in'],
            level_2_data['big_blind_amount'],
            street_data
        )

        # Calculate capital invested per player
        capital_invested = calculate_capital_invested(street_data, list(players.keys()))

        # Get winners and uncalled bets for this hand
        winners = level_2_data.get('winners', [])
        winner_amounts = {w['username']: w['amountWon'] for w in winners}
        uncalled_bets = level_2_data.get('uncalled_bets', {})
        big_blind = level_2_data['big_blind_amount']

        for player_name in players:
            # Add capital invested (dollar amount)
            invested = capital_invested.get(player_name, 0.0)
            players[player_name]['capital_invested'] = invested

            # Convert to BB
            capital_bb = invested / big_blind if big_blind > 0 else 0.0
            players[player_name]['capital_invested_bb'] = capital_bb

            # Calculate amount_collected = amountWon + uncalled_bet
            amount_won = winner_amounts.get(player_name, 0.0)
            uncalled_bet = uncalled_bets.get(player_name, 0.0)
            total_collected = amount_won + uncalled_bet

            players[player_name]['amount_collected'] = total_collected

            # Convert amount_collected to BB
            collected_bb = total_collected / big_blind if big_blind > 0 else 0.0
            players[player_name]['amount_collected_bb'] = collected_bb

            # Calculate profit/loss in BB
            profit_loss_bb = collected_bb - capital_bb
            players[player_name]['profit_loss_bb'] = profit_loss_bb

        # Assemble final hand dictionary
        # Remove temporary fields from level_2_data before merging
        final_level_2 = {k: v for k, v in level_2_data.items()
                        if k not in ['player_stacks_line', 'showdown_cards']}

        hands_data[level_2_data['hand_number']] = {
            **final_level_2,
            'players': players,
            'streets': street_data  # Include street data for fold-to-all-in detection
        }
    
    return hands_data


def export_hands_data_to_txt(hands_data: Dict[int, Dict], output_file: str = DEFAULT_TXT_OUTPUT):
    """Export the complete hands_data dictionary structure to a text file."""
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("HANDS DATA STRUCTURE - COMPLETE DICTIONARY\n")
            f.write("=" * 80 + "\n\n")
            
            # Pretty print the entire dictionary
            pp = pprint.PrettyPrinter(indent=2, width=100, stream=f)
            pp.pprint(hands_data)
            
            f.write("\n" + "=" * 80 + "\n")
            f.write(f"Total hands exported: {len(hands_data)}\n")
            f.write("=" * 80 + "\n")
    except OSError as exc:
        print(f"Error writing text output '{output_file}': {exc}")
        return
    
    print(f"Exported hands_data dictionary to {output_file}")


def export_all_hands_raw_to_txt(all_hands_raw: List[Dict[str, List[str]]], output_file: str = '3all_hands_raw.txt'):
    """Export the all_hands_raw list structure to a text file with street breakdowns (in reverse order)."""
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("ALL HANDS RAW - CHRONOLOGICAL LINE DATA WITH STREET BREAKDOWN\n")
            f.write("=" * 80 + "\n\n")
            
            # Reverse the order so Hand #1 appears last and highest hand number appears first
            reversed_hands = list(reversed(all_hands_raw))
            
            for hand_idx, hand_dict in enumerate(reversed_hands, start=1):
                raw_lines = hand_dict['raw_lines']
                preflop = hand_dict['preflop']
                flop = hand_dict['flop']
                turn = hand_dict['turn']
                river = hand_dict['river']
                other = hand_dict['other']
                
                f.write(f"\n{'='*80}\n")
                f.write(f"HAND #{hand_idx} ({len(raw_lines)} total lines)\n")
                f.write(f"{'='*80}\n")
                
                # Show all raw lines
                for line_num, line in enumerate(raw_lines, start=1):
                    f.write(f"{line_num:4d}| {line}\n")
                
                # Show street breakdown
                f.write(f"\n{'-'*80}\n")
                f.write(f"STREET BREAKDOWN:\n")
                f.write(f"{'-'*80}\n")
                
                f.write(f"\nPREFLOP ({len(preflop)} actions):\n")
                for idx, line in enumerate(preflop, start=1):
                    f.write(f"  {idx}. {line}\n")
                if not preflop:
                    f.write("  (no actions)\n")
                
                f.write(f"\nFLOP ({len(flop)} actions):\n")
                for idx, line in enumerate(flop, start=1):
                    f.write(f"  {idx}. {line}\n")
                if not flop:
                    f.write("  (no actions)\n")
                
                f.write(f"\nTURN ({len(turn)} actions):\n")
                for idx, line in enumerate(turn, start=1):
                    f.write(f"  {idx}. {line}\n")
                if not turn:
                    f.write("  (no actions)\n")
                
                f.write(f"\nRIVER ({len(river)} actions):\n")
                for idx, line in enumerate(river, start=1):
                    f.write(f"  {idx}. {line}\n")
                if not river:
                    f.write("  (no actions)\n")
                
                f.write(f"\nOTHER ({len(other)} lines):\n")
                for idx, line in enumerate(other, start=1):
                    f.write(f"  {idx}. {line}\n")
                if not other:
                    f.write("  (no lines)\n")
            
            f.write("\n" + "=" * 80 + "\n")
            f.write(f"Total hands exported: {len(all_hands_raw)}\n")
            f.write("=" * 80 + "\n")
    except OSError as exc:
        print(f"Error writing raw hands output '{output_file}': {exc}")
        return
    
    print(f"Exported all_hands_raw to {output_file}")


def export_to_csv(hands: List[Dict], output_file: str = DEFAULT_OUTPUT_FILE):
    """Export parsed hand data to CSV file."""
    rows = []
    
    for hand in hands:
        for player_name, player_data in hand['players'].items():
            row = {
                'hand_number': hand['hand_number'],
                'table_size': hand['table_size'],
                'player': player_name,
                **player_data
            }
            rows.append(row)
    
    if not rows:
        print("No data to export")
        return
    
    fieldnames = [
        'hand_number', 'table_size', 'player', 'position', 'position_number',
        'starting_stack', 'went_all_in', 'initiated_all_in', 'showed_hand',

    ]
    
    try:
        with open(output_file, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except OSError as exc:
        print(f"Error writing CSV output '{output_file}': {exc}")
        return
    
    print(f"Exported {len(rows)} player records from {len(hands)} hands to {output_file}")


def detect_fold_to_all_in(street_lines: List[str], players_in_hand: List[str]) -> Dict[str, Dict]:
    """
    Detect which players faced an all-in and whether they folded.

    Args:
        street_lines: Action lines from a specific street
        players_in_hand: List of player names in the hand

    Returns:
        Dict with player names as keys and their response to all-in:
        {
            'player_name': {
                'faced_all_in': bool,
                'folded_to_all_in': bool,
                'aggressor': str or None  # Name of player who went all-in
            }
        }
    """
    result = {player: {'faced_all_in': False, 'folded_to_all_in': False, 'aggressor': None} for player in players_in_hand}

    # Track players who have already acted before all-in
    players_who_acted = set()
    all_in_occurred = False
    all_in_player = None

    for line in street_lines:
        # Extract player name from line
        player_match = re.search(r'"(.+?) @"', line)
        if not player_match:
            continue

        player_name = player_match.group(1).replace(' @', '')

        if player_name not in players_in_hand:
            continue

        line_lower = line.lower()

        # Check if this player went all-in
        if 'all in' in line_lower:
            all_in_occurred = True
            all_in_player = player_name
            continue

        # If all-in has occurred, track other players' responses
        if all_in_occurred:
            # Skip the player who went all-in
            if player_name == all_in_player:
                continue

            # This player faced the all-in
            result[player_name]['faced_all_in'] = True
            result[player_name]['aggressor'] = all_in_player

            # Check their action
            if 'folds' in line_lower:
                result[player_name]['folded_to_all_in'] = True
            elif 'calls' in line_lower or 'raises' in line_lower:
                result[player_name]['folded_to_all_in'] = False
        else:
            # Track players who acted before all-in (early folds/etc)
            players_who_acted.add(player_name)

    # Players who acted before all-in didn't face it
    for player in players_who_acted:
        if not result[player]['faced_all_in']:
            result[player]['faced_all_in'] = False
            result[player]['folded_to_all_in'] = False

    return result


def calculate_capital_invested(streets: Dict[str, List[str]], players: List[str]) -> Dict[str, float]:
    """
    Calculate total capital invested by each player across all streets.

    For each street, finds the latest (highest) monetary action from each player:
    - Posts (small blind, big blind)
    - Bets
    - Calls
    - Raises

    Args:
        streets: Dict with keys 'preflop', 'flop', 'turn', 'river', 'other'
        players: List of player names in the hand

    Returns:
        Dict mapping player name to total capital invested (float)
    """
    # Patterns to extract money amounts from action lines
    # Match patterns like: posts a small blind of X, posts a big blind of X
    post_pattern = re.compile(r'"(.+?) @" posts a (?:small|big) blind of ([\d.]+)')
    # Match patterns like: bets X, calls X, raises to X
    action_pattern = re.compile(r'"(.+?) @" (bets|calls|raises to) ([\d.]+)')

    # Track capital invested per player
    capital_invested = {player: 0.0 for player in players}

    # Process each street in order
    for street_name in ['preflop', 'flop', 'turn', 'river']:
        street_lines = streets.get(street_name, [])

        # Track the latest (highest) investment per player on this street
        street_investments = {player: 0.0 for player in players}

        for line in street_lines:
            # Check for blind posts
            post_match = post_pattern.search(line)
            if post_match:
                player_name = post_match.group(1).replace(' @', '')
                amount = float(post_match.group(2))
                street_investments[player_name] = amount
                continue

            # Check for bet/call/raise actions
            action_match = action_pattern.search(line)
            if action_match:
                player_name = action_match.group(1).replace(' @', '')
                amount = float(action_match.group(3))

                # For raises, this is the total amount (not additional)
                # For bets and calls, this is also the amount put in
                street_investments[player_name] = amount

        # Add this street's investments to total capital invested
        for player in players:
            capital_invested[player] += street_investments[player]

    return capital_invested


def aggregate_all_in_stats(hands_data: Dict[int, Dict]) -> Dict[str, Dict]:
    """
    Aggregate all-in statistics across all hands for each player.

    Args:
        hands_data: Complete hands data dictionary

    Returns:
        Dict keyed by player name with all-in statistics:
        {
            'player_name': {
                'total_hands_played': int,
                'total_all_ins': int,
                'all_ins_won': int,
                'all_in_win_rate': float,
                'win_by_type': {
                    'initiator all in': {'wins': int, 'total': int, 'bb_won': float},
                    'desperate initiator all in': {...},
                    'calling all in': {...},
                    'desperate calling all in': {...},
                    're-shove all in': {...},
                    'desperate re-shove all in': {...},
                    'other all in': {...},
                    'desperate other all in': {...}
                }
            }
        }
    """
    player_stats = {}

    # All possible all-in types
    all_in_types = [
        'initiator all in',
        'desperate initiator all in',
        'calling all in',
        'desperate calling all in',
        're-shove all in',
        'desperate re-shove all in',
        'other all in',
        'desperate other all in'
    ]

    for hand_data in hands_data.values():
        players = hand_data.get('players', {})
        winners = hand_data.get('winners', [])
        streets = hand_data.get('streets', {})

        # Create set of winner usernames for easy lookup
        winner_names = {w['username'] for w in winners}

        # Get list of players in this hand
        players_in_hand = list(players.keys())

        # Check each street for fold-to-all-in situations
        for street_name in ['preflop', 'flop', 'turn', 'river']:
            street_lines = streets.get(street_name, [])
            if street_lines:
                fold_results = detect_fold_to_all_in(street_lines, players_in_hand)

                # Update player stats based on fold results
                for player_name, fold_data in fold_results.items():
                    if player_name in player_stats:
                        if fold_data['faced_all_in']:
                            player_stats[player_name]['times_faced_all_in'] += 1
                            if fold_data['folded_to_all_in']:
                                player_stats[player_name]['times_folded_to_all_in'] += 1
                                # Track amount invested when folding (in BB)
                                capital_invested_bb = players[player_name].get('capital_invested_bb', 0.0)
                                player_stats[player_name]['fold_to_all_in_amounts'].append(capital_invested_bb)

                                # Track player-vs-player fold statistics
                                aggressor = fold_data['aggressor']
                                if aggressor:
                                    # Track who made this player fold (with BB lost)
                                    if aggressor not in player_stats[player_name]['folded_to_opponent']:
                                        player_stats[player_name]['folded_to_opponent'][aggressor] = {'count': 0, 'bb_lost': 0.0}
                                    player_stats[player_name]['folded_to_opponent'][aggressor]['count'] += 1
                                    player_stats[player_name]['folded_to_opponent'][aggressor]['bb_lost'] += capital_invested_bb

                                    # Track who this aggressor made fold (with BB gained)
                                    if aggressor in player_stats:
                                        if player_name not in player_stats[aggressor]['folds_caused']:
                                            player_stats[aggressor]['folds_caused'][player_name] = {'count': 0, 'bb_gained': 0.0}
                                        player_stats[aggressor]['folds_caused'][player_name]['count'] += 1
                                        player_stats[aggressor]['folds_caused'][player_name]['bb_gained'] += capital_invested_bb

        for player_name, player_data in players.items():
            # Initialize player stats if not exists
            if player_name not in player_stats:
                player_stats[player_name] = {
                    'total_hands_played': 0,
                    'total_all_ins': 0,
                    'all_ins_won': 0,
                    'all_in_to_showdown': 0,
                    'all_in_no_showdown': 0,
                    'showdowns_won': 0,
                    'times_faced_all_in': 0,
                    'times_folded_to_all_in': 0,
                    'fold_to_all_in_amounts': [],  # Track individual fold amounts for median/average
                    'folds_caused': {},  # Track who this player made fold: {opponent: {'count': int, 'bb_gained': float}}
                    'folded_to_opponent': {},  # Track who made this player fold: {opponent: {'count': int, 'bb_lost': float}}
                    'win_by_type': {}
                }
                # Initialize all all-in types
                for ai_type in all_in_types:
                    player_stats[player_name]['win_by_type'][ai_type] = create_all_in_type_stats()

            # Increment hands played
            player_stats[player_name]['total_hands_played'] += 1

            # Check if player went all-in
            all_in_type = player_data.get('all_in_type')
            if all_in_type:
                player_stats[player_name]['total_all_ins'] += 1

                # Track if all-in went to showdown
                if player_data.get('showed_hand'):
                    player_stats[player_name]['all_in_to_showdown'] += 1

                    # Check if won the showdown
                    if player_name in winner_names:
                        player_stats[player_name]['showdowns_won'] += 1
                else:
                    player_stats[player_name]['all_in_no_showdown'] += 1

                # Ensure this all-in type exists in stats
                if all_in_type not in player_stats[player_name]['win_by_type']:
                    player_stats[player_name]['win_by_type'][all_in_type] = create_all_in_type_stats()

                # Increment total for this all-in type
                player_stats[player_name]['win_by_type'][all_in_type]['total'] += 1

                # Accumulate amount collected in BB (bb_won)
                amount_collected_bb = player_data.get('amount_collected_bb', 0.0)
                player_stats[player_name]['win_by_type'][all_in_type]['bb_won'] += amount_collected_bb

                # Accumulate profit/loss in BB (bb_total)
                profit_loss_bb = player_data.get('profit_loss_bb', 0.0)
                player_stats[player_name]['win_by_type'][all_in_type]['bb_total'] += profit_loss_bb

                # Accumulate risk
                risk = player_data.get('capital_invested', 0.0)
                bb_risk = player_data.get('capital_invested_bb', 0.0)
                player_stats[player_name]['win_by_type'][all_in_type]['risk'] += risk
                player_stats[player_name]['win_by_type'][all_in_type]['bb_risk'] += bb_risk

                # Track wins
                if player_name in winner_names:
                    player_stats[player_name]['all_ins_won'] += 1
                    player_stats[player_name]['win_by_type'][all_in_type]['wins'] += 1

    # Calculate win rates and fold-to-all-in percentages
    for player_name, stats in player_stats.items():
        if stats['total_all_ins'] > 0:
            stats['all_in_win_rate'] = (stats['all_ins_won'] / stats['total_all_ins']) * 100
        else:
            stats['all_in_win_rate'] = 0.0

        if stats['times_faced_all_in'] > 0:
            stats['fold_to_all_in_percentage'] = (stats['times_folded_to_all_in'] / stats['times_faced_all_in']) * 100
        else:
            stats['fold_to_all_in_percentage'] = 0.0

        # Calculate median and average fold amounts
        fold_amounts = stats['fold_to_all_in_amounts']
        if fold_amounts:
            stats['fold_to_all_in_median_bb'] = statistics.median(fold_amounts)
            stats['fold_to_all_in_average_bb'] = statistics.mean(fold_amounts)
        else:
            stats['fold_to_all_in_median_bb'] = 0.0
            stats['fold_to_all_in_average_bb'] = 0.0

        # Calculate showdown percentages
        if stats['total_all_ins'] > 0:
            stats['showdown_pct'] = (stats['all_in_to_showdown'] / stats['total_all_ins']) * 100
        else:
            stats['showdown_pct'] = 0.0

        if stats['all_in_to_showdown'] > 0:
            stats['showdown_win_pct'] = (stats['showdowns_won'] / stats['all_in_to_showdown']) * 100
        else:
            stats['showdown_win_pct'] = 0.0

        # Calculate BB per all-in (profit/loss)
        if stats['total_all_ins'] > 0:
            total_bb_total = 0.0
            for ai_type in stats['win_by_type'].values():
                total_bb_total += ai_type['bb_total']
            stats['bb_per_all_in'] = total_bb_total / stats['total_all_ins']
        else:
            stats['bb_per_all_in'] = 0.0

        # Calculate bb_won_per_risk for each all-in type
        for ai_type, type_stats in stats['win_by_type'].items():
            bb_won = type_stats['bb_won']  # Amount collected
            bb_risk = type_stats['bb_risk']  # Amount invested

            # BB Won per Risk = ROI ratio (collected / invested)
            if bb_risk > 0:
                type_stats['bb_won_per_risk'] = (bb_won - bb_risk) / bb_risk
            else:
                type_stats['bb_won_per_risk'] = 0.0

    return player_stats


def export_all_in_stats_report(player_stats: Dict[str, Dict], hands_data: Dict[int, Dict],
                                output_file: str = '3all_in_stats_report.txt'):
    """
    Export formatted all-in statistics report to a text file.

    Args:
        player_stats: Aggregated player statistics from aggregate_all_in_stats()
        hands_data: Complete hands data (for counting hands with all-ins)
        output_file: Output file path
    """
    # Count total hands and hands with all-ins
    total_hands = len(hands_data)
    hands_with_all_ins = sum(1 for h in hands_data.values() if h.get('all_in') != 'N/A')

    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("ALL-IN STATISTICS SUMMARY\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Total Hands Analyzed: {total_hands}\n")
            f.write(f"Hands with All-Ins: {hands_with_all_ins}\n\n")

            # Sort players by name
            for player_name in sorted(player_stats.keys()):
                stats = player_stats[player_name]

                f.write("-" * 80 + "\n")
                f.write(f"PLAYER: {player_name}\n")
                f.write("-" * 80 + "\n")
                f.write(f"Total Hands Played: {stats['total_hands_played']}\n")
                f.write(f"Total All-Ins: {stats['total_all_ins']}\n")

                # Calculate all-in percentage
                if stats['total_hands_played'] > 0:
                    all_in_pct = (stats['total_all_ins'] / stats['total_hands_played']) * 100
                else:
                    all_in_pct = 0.0
                f.write(f"All-In Percentage: {all_in_pct:.2f}%\n")

                f.write(f"All-Ins Won: {stats['all_ins_won']}\n")
                f.write(f"All-In Win Rate: {stats['all_in_win_rate']:.2f}%\n")

                # Format BB per all-in
                bb_per_ai = stats['bb_per_all_in']
                bb_sign = '+' if bb_per_ai >= 0 else ''
                f.write(f"BB per All-In: {bb_sign}{bb_per_ai:.2f} BB\n\n")

                f.write(f"Times Faced All-In: {stats['times_faced_all_in']}\n")
                f.write(f"Times Folded to All-In: {stats['times_folded_to_all_in']}\n")
                f.write(f"Fold to All-In %: {stats['fold_to_all_in_percentage']:.2f}%\n")
                f.write(f"Average BB Lost on Fold to All-In: {stats['fold_to_all_in_average_bb']:.2f} BB\n")
                f.write(f"Median BB Lost on Fold to All-In: {stats['fold_to_all_in_median_bb']:.2f} BB\n\n")

                f.write(f"All-In to Showdown: {stats['all_in_to_showdown']}\n")
                f.write(f"All-In to Folds: {stats['all_in_no_showdown']}\n")
                f.write(f"Showdown %: {stats['showdown_pct']:.2f}%\n")
                f.write(f"Showdowns Won: {stats['showdowns_won']}\n")
                f.write(f"Showdown Win %: {stats['showdown_win_pct']:.2f}%\n\n")

                f.write("All-In Type Distribution:\n")
                f.write(f"  Total All-Ins: {stats['total_all_ins']}\n\n")

                # Header row
                f.write(f"  {'Type':<32} {'Count':>5}  {'% Total':>8}  {'Wins':>5}  {'Win%':>8}  {'BB Risk':>10}  {'BB Won':>10}  {'BB Total':>10}  {'ROI':>8}\n")
                f.write(f"  {'-'*32} {'-'*5}  {'-'*8}  {'-'*5}  {'-'*8}  {'-'*10}  {'-'*10}  {'-'*10}  {'-'*8}\n")

                total_bb_won = 0.0
                total_count = 0
                total_wins = 0
                total_risk = 0.0
                total_bb_risk = 0.0
                total_bb_total = 0.0

                for ai_type in [
                    'initiator all in',
                    'desperate initiator all in',
                    'calling all in',
                    'desperate calling all in',
                    're-shove all in',
                    'desperate re-shove all in',
                    'other all in',
                    'desperate other all in'
                ]:
                    type_stats = stats['win_by_type'].get(ai_type, create_all_in_type_stats())
                    wins = type_stats['wins']
                    count = type_stats['total']
                    bb_won = type_stats['bb_won']
                    risk = type_stats['risk']
                    bb_risk = type_stats['bb_risk']
                    bb_total = type_stats['bb_total']
                    bb_won_per_risk = type_stats['bb_won_per_risk']

                    total_bb_won += bb_won
                    total_count += count
                    total_wins += wins
                    total_risk += risk
                    total_bb_risk += bb_risk
                    total_bb_total += bb_total

                    # Calculate % of total
                    if stats['total_all_ins'] > 0:
                        pct_total = (count / stats['total_all_ins']) * 100
                        pct_total_str = f"{pct_total:.1f}%"
                    else:
                        pct_total_str = "0.0%"

                    # Calculate win rate for this type
                    if count > 0:
                        win_rate = (wins / count) * 100
                        win_rate_str = f"{win_rate:.1f}%"
                    else:
                        win_rate_str = "N/A"

                    # Format values
                    bb_risk_str = f"{bb_risk:.1f}"
                    bb_won_str = f"{bb_won:+.1f}"
                    bb_total_str = f"{bb_total:.1f}"
                    roi_str = f"{bb_won_per_risk*100:.1f}%" if bb_risk > 0 else "N/A"

                    # Format type name
                    type_label = ai_type.capitalize()

                    f.write(f"  {type_label:<32} {count:>5}  {pct_total_str:>8}  {wins:>5}  {win_rate_str:>8}  {bb_risk_str:>10}  {bb_won_str:>10}  {bb_total_str:>10}  {roi_str:>8}\n")

                # Total row
                f.write(f"  {'-'*32} {'-'*5}  {'-'*8}  {'-'*5}  {'-'*8}  {'-'*10}  {'-'*10}  {'-'*10}  {'-'*8}\n")
                overall_win_rate_str = f"{stats['all_in_win_rate']:.1f}%"
                total_bb_risk_str = f"{total_bb_risk:.1f}"
                total_bb_won_str = f"{total_bb_won:+.1f}"
                total_bb_total_str = f"{total_bb_total:.1f}"
                total_roi_str = f"{(total_bb_total/total_bb_risk)*100:.1f}%" if total_bb_risk > 0 else "N/A"
                f.write(f"  {'TOTAL:':<32} {total_count:>5}  {'100.0%':>8}  {total_wins:>5}  {overall_win_rate_str:>8}  {total_bb_risk_str:>10}  {total_bb_won_str:>10}  {total_bb_total_str:>10}  {total_roi_str:>8}\n")
                f.write("\n")

            # Player-vs-Player Fold Statistics
            f.write("=" * 80 + "\n")
            f.write("PLAYER-VS-PLAYER FOLD STATISTICS\n")
            f.write("=" * 80 + "\n\n")

            # For each player, show who they make fold most often
            for player_name in sorted(player_stats.keys()):
                stats = player_stats[player_name]
                folds_caused = stats.get('folds_caused', {})

                if folds_caused:
                    f.write(f"{player_name} - Folds Caused:\n")
                    # Sort by fold count (descending)
                    sorted_folds = sorted(folds_caused.items(), key=lambda x: x[1]['count'], reverse=True)

                    total_folds = 0
                    total_bb_gained = 0.0

                    for opponent, fold_data in sorted_folds:
                        count = fold_data['count']
                        bb_gained = fold_data['bb_gained']
                        total_folds += count
                        total_bb_gained += bb_gained
                        f.write(f"  Made {opponent} fold: {count} times, +{bb_gained:.2f} BB \n")

                    f.write(f"  Total folds caused: {total_folds}, Total BB gained: +{total_bb_gained:.2f} BB\n\n")

            f.write("=" * 80 + "\n")
            f.write("END OF REPORT\n")
            f.write("=" * 80 + "\n")

    except OSError as exc:
        print(f"Error writing all-in stats report '{output_file}': {exc}")
        return

    print(f"Exported all-in statistics report to {output_file}")


if __name__ == '__main__':
    import sys
    import io
    
    # Ensure UTF-8 output for card symbols
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    # Parse command line arguments
    csv_file = DEFAULT_INPUT_FILE
    output_file = DEFAULT_OUTPUT_FILE
    username = DEFAULT_USERNAME
    
    # Simple argument parsing
    args = sys.argv[1:]
    positional_args = []
    i = 0
    
    while i < len(args):
        if args[i] == '--username' and i + 1 < len(args):
            username = args[i + 1]
            i += 2
        else:
            positional_args.append(args[i])
            i += 1
    
    # Process positional arguments
    if len(positional_args) >= 1:
        csv_file = positional_args[0]
    if len(positional_args) >= 2:
        output_file = positional_args[1]
    
    # Show what we're using
    if len(sys.argv) == 1:
        print(f"No arguments specified. Using defaults:")
        print(f"  Input: {csv_file}")
        print(f"  Username: {username if username else 'None (hole cards not extracted)'}")
    else:
        print(f"Configuration:")
        print(f"  Input: {csv_file}")
        print(f"  Output: {output_file}")
        print(f"  Username: {username if username else 'None (hole cards not extracted)'}")
    
    # Ensure output filename starts with "3" per naming convention
    output_file = ensure_output_prefix(output_file)
    
    print(f"\nParsing hands from {csv_file}...")
    
    # Phase 1: Collect raw data
    all_hands_raw = parse_hands_from_csv(csv_file)
    
    print(f"Collected {len(all_hands_raw)} hands as raw data")
    
    # Phase 2: Initialize data structure (with optional username for hole cards)
    hands_data = build_complete_hands_data(all_hands_raw, username=username)
    
    print(f"Initialized {len(hands_data)} hands with player data")
    
    if username:
        hands_with_cards = sum(1 for hand in hands_data.values() if hand['hole_cards'] is not None)
        print(f"Extracted hole cards for {hands_with_cards} hands (username: {username})")
    
    if hands_data:
        # Export all_hands_raw to txt file
        raw_output = output_file.replace('.csv', '_raw.txt') if output_file.endswith('.csv') else '3all_hands_raw.txt'
        raw_output = ensure_output_prefix(raw_output)
        export_all_hands_raw_to_txt(all_hands_raw, raw_output)
        
        # Export dictionary to txt file (ensure it starts with "3")
        if output_file.endswith('.csv'):
            txt_output = output_file.replace('.csv', '_structure.txt')
            txt_output = ensure_output_prefix(txt_output)
        else:
            txt_output = DEFAULT_TXT_OUTPUT
        export_hands_data_to_txt(hands_data, txt_output)

        # Generate and export all-in statistics report
        print(f"\nGenerating all-in statistics...")
        player_stats = aggregate_all_in_stats(hands_data)
        all_in_report_output = '3all_in_stats_report.txt'
        export_all_in_stats_report(player_stats, hands_data, all_in_report_output)

        # Show first hand as example
        first_hand_num = list(hands_data.keys())[0]
        first_hand = hands_data[first_hand_num]
        print(f"\nExample - Hand #{first_hand['hand_number']} (Table size: {first_hand['table_size']}):")
        print(f"  Small Blind: {first_hand.get('small_blind_amount', 0)}")
        print(f"  Big Blind: {first_hand.get('big_blind_amount', 0)}")
        print(f"  All-in: {first_hand.get('all_in', 'N/A')}")
        if first_hand['hole_cards']:
            print(f"  Your Hole Cards (from 'Your hand is'): {first_hand['hole_cards']}")
        for player_name, player_data in first_hand['players'].items():
            print(f"  {player_name} (Seat #{player_data['position_number']}):")
            print(f"    Stack: ${player_data['starting_stack']}")
            print(f"    Position: {player_data['position']}")
            if player_data['hole_cards']:
                print(f"    Hole Cards (shown at showdown): {player_data['hole_cards']}")

