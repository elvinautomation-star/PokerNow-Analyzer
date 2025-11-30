#!/usr/bin/env python3
"""
Poker Hand Parser

Parses cleaned PokerNow CSV logs sequentially to track all players, positions,
and actions for complete hand history analysis.

Usage:
    python 1BPokerHandParser.py <cleaned_csv_file> [output_csv]
"""

import csv
import re
from typing import List, Dict, Optional, Tuple


def parse_hands_from_csv(csv_file: str) -> Tuple[List[Dict], List[List[str]]]:
    """
    Parse all hands from a cleaned PokerNow CSV log file.
    
    Args:
        csv_file: Path to cleaned CSV file
    
    Returns:
        Tuple of (parsed hand data, raw hand lines)
    """
    hands = []
    all_hands_raw = []
    current_hand_lines = []
    in_hand = False
    current_hand_num = None
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        next(reader)  # Skip header
        
        for row in reader:
            if not row:
                continue
            
            line = row[0]
            
            # Log is in reverse chronological order (bottom to top)
            # Collect lines from "-- ending hand #X" to "-- starting hand #X"
            
            if '-- ending hand #' in line and not in_hand:
                match = re.search(r'-- ending hand #(\d+)', line)
                if match:
                    current_hand_num = int(match.group(1))
                    in_hand = True
                    current_hand_lines = []
            
            elif in_hand:
                current_hand_lines.append(line)
                
                if '-- starting hand #' in line:
                    match = re.search(r'-- starting hand #(\d+)', line)
                    if match and int(match.group(1)) == current_hand_num:
                        # Save raw lines in chronological order (reverse them)
                        all_hands_raw.append(list(reversed(current_hand_lines)))
                        
                        # Parse the complete hand
                        hand_data = parse_single_hand(current_hand_lines, current_hand_num)
                        if hand_data:
                            hands.append(hand_data)
                        
                        in_hand = False
                        current_hand_lines = []
                        current_hand_num = None
    
    return hands, all_hands_raw


"""
def parse_single_hand(hand_lines: List[str], hand_number: int) -> Optional[Dict]:
    """
    Parse a single hand sequentially to extract all player data and positions.
    
    Args:
        hand_lines: List of lines for one hand (between end and start markers)
        hand_number: The hand number
    
    Returns:
        Dict with hand_number, table_size, and players dict
    """
    # Reverse lines to read chronologically (start to end)
    hand_lines = list(reversed(hand_lines))
    
    dealer = None
    player_data = {}
    small_blind_player = None
    big_blind_player = None
    run_twice = False
    
    # Step 1: Extract dealer and initialize players from starting line and player stacks
    for line in hand_lines:
        # Get dealer from starting line
        if '-- starting hand #' in line and dealer is None:
            dealer = extract_dealer(line)
        
        # Initialize all players from Player stacks line
        if 'Player stacks:' in line and not player_data:
            player_data = parse_player_stacks_with_seats(line)
            break
    
    if not player_data:
        return None
    
    table_size = len(player_data)
    
    # Step 2: Sequential parsing for blinds and actions
    for line in hand_lines:
        # Detect small blind
        if 'posts a small blind' in line and small_blind_player is None:
            blind_info = parse_blind_post(line)
            if blind_info:
                small_blind_player = blind_info['player']
                if small_blind_player in player_data:
                    player_data[small_blind_player]['position'] = 'SB'
        
        # Detect big blind
        elif 'posts a big blind' in line and big_blind_player is None:
            blind_info = parse_blind_post(line)
            if blind_info:
                big_blind_player = blind_info['player']
                if big_blind_player in player_data:
                    player_data[big_blind_player]['position'] = 'BB'
        
        # Check for run twice
        elif 'All players in hand choose to run it twice' in line:
            run_twice = True
        
        # Parse all-in actions
        elif 'and go all in' in line:
            all_in_info = parse_all_in(line)
            if all_in_info and all_in_info['player'] in player_data:
                player = all_in_info['player']
                player_data[player]['went_all_in'] = True
                player_data[player]['initiated_all_in'] = all_in_info['initiated']
        
        # Parse showdown
        elif 'shows a' in line:
            showdown_info = parse_showdown(line)
            if showdown_info and showdown_info['player'] in player_data:
                player = showdown_info['player']
                player_data[player]['showed_hand'] = showdown_info['cards']
        
        # Parse winners
        elif 'collected' in line and 'from pot' in line:
            winner_info = parse_winner(line)
            if winner_info and winner_info['player'] in player_data:
                player = winner_info['player']
                if winner_info['is_second_run']:
                    player_data[player]['won_second_run'] = True
                    player_data[player]['second_run_hand'] = winner_info['hand_type']
                else:
                    player_data[player]['won_first_run'] = True
                    player_data[player]['first_run_hand'] = winner_info['hand_type']
    
    # Step 3: Calculate positions for remaining players
    if dealer and small_blind_player and big_blind_player:
        calculate_positions(player_data, dealer, small_blind_player, big_blind_player)
    
    # Set run_twice for all players
    for player in player_data:
        player_data[player]['run_twice'] = run_twice
    
    return {
        'hand_number': hand_number,
        'table_size': table_size,
        'players': player_data
    }


def parse_player_stacks_with_seats(line: str) -> Dict[str, Dict]:
    """
    Parse Player stacks line and initialize all players with seat numbers.
    
    Example: "Player stacks: #2 "Yuumi @" (118.94) | #4 "jos @" (55.07) ..."
    
    Returns:
        Dict of {player_name: {position_number, starting_stack, ...}}
    """
    players = {}
    pattern = r'#(\d+)\s+"(.+?)"\s+\(([\d.]+)\)'
    matches = re.findall(pattern, line)
    
    for seat_num, player_name, stack in matches:
        players[player_name] = {
            'position_number': int(seat_num),
            'starting_stack': float(stack),
            'position': 'Unknown',  # Will be calculated later
            'went_all_in': False,
            'initiated_all_in': False,
            'showed_hand': 'N/A',
            'run_twice': False,
            'won_first_run': False,
            'won_second_run': False,
            'first_run_hand': 'N/A',
            'second_run_hand': 'N/A'
        }
    
    return players


def extract_dealer(line: str) -> Optional[str]:
    """
    Extract dealer name from starting hand line.
    
    Example: "-- starting hand #100 (...) (dealer: "jos @") --"
    
    Returns:
        Dealer name
    """
    pattern = r'\(dealer: "(.+?)"\)'
    match = re.search(pattern, line)
    return match.group(1) if match else None


def parse_blind_post(line: str) -> Optional[Dict]:
    """
    Parse blind posting action.
    
    Example: "Ham @" posts a small blind of 0.25
    
    Returns:
        Dict with {player, blind_type, amount}
    """
    pattern = r'"(.+?)"\s+posts a (small|big) blind of ([\d.]+)'
    match = re.search(pattern, line)
    
    if match:
        return {
            'player': match.group(1),
            'blind_type': match.group(2),
            'amount': float(match.group(3))
        }
    
    return None


def calculate_positions(player_data: Dict, dealer: str, small_blind: str, big_blind: str):
    """
    Calculate positions for all players based on dealer button and seat numbers.
    
    Position order (clockwise): Button → SB → BB → UTG → ...
    
    Args:
        player_data: Dict of players with position_number
        dealer: Dealer player name
        small_blind: Small blind player name
        big_blind: Big blind player name
    """
    # Get sorted list of (player, seat_number)
    sorted_players = sorted(
        [(name, data['position_number']) for name, data in player_data.items()],
        key=lambda x: x[1]
    )
    
    # Find dealer index
    dealer_idx = None
    for idx, (player, seat) in enumerate(sorted_players):
        if player == dealer:
            dealer_idx = idx
            player_data[player]['position'] = 'BTN'
            break
    
    if dealer_idx is None:
        return
    
    # Calculate positions clockwise from dealer
    table_size = len(sorted_players)
    
    # Position names for different table sizes
    # BTN, SB, BB already set, now set remaining positions
    position_names = {
        3: ['BTN', 'SB', 'BB'],
        4: ['BTN', 'SB', 'BB', 'UTG'],
        5: ['BTN', 'SB', 'BB', 'UTG', 'CO'],
        6: ['BTN', 'SB', 'BB', 'UTG', 'MP', 'CO'],
        7: ['BTN', 'SB', 'BB', 'UTG', 'UTG+1', 'MP', 'CO'],
        8: ['BTN', 'SB', 'BB', 'UTG', 'UTG+1', 'UTG+2', 'MP', 'CO'],
        9: ['BTN', 'SB', 'BB', 'UTG', 'UTG+1', 'UTG+2', 'LJ', 'HJ', 'CO'],
        10: ['BTN', 'SB', 'BB', 'UTG', 'UTG+1', 'UTG+2', 'UTG+3', 'LJ', 'HJ', 'CO']
    }
    
    positions = position_names.get(table_size, ['BTN'] + ['SB', 'BB'] + [f'P{i}' for i in range(3, table_size + 1)])
    
    # Assign positions
    for i in range(table_size):
        player_idx = (dealer_idx + i) % table_size
        player_name = sorted_players[player_idx][0]
        
        # Skip if already set (BTN, SB, BB)
        if player_data[player_name]['position'] in ['BTN', 'SB', 'BB']:
            continue
        
        # Assign position
        player_data[player_name]['position'] = positions[i] if i < len(positions) else f'P{i}'


def parse_all_in(line: str) -> Optional[Dict]:
    """
    Parse all-in action.
    
    Returns:
        Dict with {player, initiated}
    """
    pattern = r'"(.+?)"\s+(calls|bets|raises to)\s+[\d.]+\s+and go all in'
    match = re.search(pattern, line)
    
    if match:
        player = match.group(1)
        action = match.group(2)
        initiated = action in ['bets', 'raises to']
        
        return {'player': player, 'initiated': initiated}
    
    return None


def parse_showdown(line: str) -> Optional[Dict]:
    """Parse showdown cards."""
    pattern = r'"(.+?)"\s+shows a (.+?)\.'
    match = re.search(pattern, line)
    
    if match:
        return {
            'player': match.group(1),
            'cards': match.group(2).strip()
        }
    
    return None


def parse_winner(line: str) -> Optional[Dict]:
    """Parse winner information."""
    is_second_run = 'on the second run' in line
    clean_line = line.replace(' on the second run', '')
    
    pattern = r'"(.+?)"\s+collected [\d.]+ from pot(?:\s+with (.+?)\s+\(combination:)?'
    match = re.search(pattern, clean_line)
    
    if match:
        return {
            'player': match.group(1),
            'hand_type': match.group(2).strip() if match.group(2) else 'N/A',
            'is_second_run': is_second_run
        }
    
    return None


"""


def parse_starting_stacks(all_hands_raw: List[List[str]]) -> Dict[int, Dict]:
    """
    Initialize complete data structure from all_hands_raw.
    Creates skeleton with all players, starting stacks, and default values.
    
    Args:
        all_hands_raw: List of hands, each hand is a list of lines in chronological order
    
    Returns:
        Dict keyed by hand_number with complete initialized structure
    """
    Put it into a... Thank you. Thank you.hands_data = {}
    
    for hand_lines in all_hands_raw:
        hand_number = None
        player_stacks_line = None
        
        # Find hand number and player stacks line
        for line in hand_lines:
            # Extract hand number from starting line
            if '-- starting hand #' in line and hand_number is None:
                match = re.search(r'-- starting hand #(\d+)', line)
                if match:
                    hand_number = int(match.group(1))
            
            # Find player stacks line
            if 'Player stacks:' in line:
                player_stacks_line = line
                break
        
        # Skip if we couldn't find required data
        if hand_number is None or player_stacks_line is None:
            continue
        
        # Parse player stacks
        players = {}
        pattern = r'#(\d+)\s+"(.+?)"\s+\(([\d.]+)\)'
        matches = re.findall(pattern, player_stacks_line)
        
        for seat_num, player_name, stack in matches:
            players[player_name] = {
                'position_number': int(seat_num),
                'starting_stack': float(stack),
                'position': 'Unknown',
                'went_all_in': False,
                'initiated_all_in': False,
                'showed_hand': 'N/A',
                'run_twice': False,
                'won_first_run': False,
                'won_second_run': False,
                'first_run_hand': 'N/A',
                'second_run_hand': 'N/A'
            }
        
        # Store hand data
        hands_data[hand_number] = {
            'hand_number': hand_number,
            'table_size': len(players),
            'players': players
        }
    
    return hands_data


def export_to_csv(hands: List[Dict], output_file: str = 'poker_analysis.csv'):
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
        'run_twice', 'won_first_run', 'won_second_run',
        'first_run_hand', 'second_run_hand'
    ]
    
    with open(output_file, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    
    print(f"Exported {len(rows)} player records from {len(hands)} hands to {output_file}")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python 1BPokerHandParser.py <cleaned_csv_file> [output_csv]")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else 'poker_analysis.csv'
    
    print(f"Parsing hands from {csv_file}...")
    
    hands, all_hands_raw = parse_hands_from_csv(csv_file)
    
    print(f"\nParsed {len(hands)} hands")
    
    if hands:
        # Show first hand as example
        first_hand = hands[0]
        print(f"\nExample - Hand #{first_hand['hand_number']} (Table size: {first_hand['table_size']}):")
        for player_name, player_data in first_hand['players'].items():
            print(f"  {player_name} (Seat #{player_data['position_number']}, {player_data['position']}):")
            print(f"    Stack: ${player_data['starting_stack']}")
            print(f"    All-in: {player_data['went_all_in']} (initiated: {player_data['initiated_all_in']})")
            print(f"    Showed: {player_data['showed_hand']}")
            print(f"    Won: 1st={player_data['won_first_run']}, 2nd={player_data['won_second_run']}")
        
        # Export to CSV
        export_to_csv(hands, output_file)
