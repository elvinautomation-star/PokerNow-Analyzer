#!/usr/bin/env python3
""" 
Poker Hand Parser - Rebuilt Version

Parses cleaned PokerNow CSV logs using all_hands_raw structure.
Each hand is stored as an array of lines in chronological order.

Usage:
    python 1B2PokerHandParser.py <cleaned_csv_file> [output_csv]
""" 

import csv
import pprint
import re
from typing import Dict, List, Optional, Tuple

# Default values
DEFAULT_POSITION = 'Unknown'
DEFAULT_HAND_TYPE = 'N/A'
DEFAULT_SHOWDOWN_HAND = 'No showdown'
DEFAULT_OUTPUT_FILE = '3poker_analysis.csv'
DEFAULT_TXT_OUTPUT = '3hands_data_output.txt'

# Poker log markers
STARTING_HAND_MARKER = '-- starting hand #'
ENDING_HAND_MARKER = '-- ending hand #'
PLAYER_STACKS_MARKER = 'Player stacks:'

# Compiled regular expressions
HAND_NUMBER_PATTERN = re.compile(r'-- (?:starting|ending) hand #(\d+)')
PLAYER_STACK_PATTERN = re.compile(r'#(\d+)\s+"(.+?)"\s+\(([\d.]+)\)')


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
    
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            try:
                next(reader)  # Skip header
            except StopIteration:
                return hands, all_hands_raw
            
            for row in reader:
                if not row:
                    continue
                
                line = row[0]
                
                # Log is in reverse chronological order (bottom to top)
                # Collect lines from "-- ending hand #X" to "-- starting hand #X"
                
                if ENDING_HAND_MARKER in line and not in_hand:
                    match = HAND_NUMBER_PATTERN.search(line)
                    if match:
                        current_hand_num = int(match.group(1))
                        in_hand = True
                        current_hand_lines = []
                
                elif in_hand:
                    current_hand_lines.append(line)
                    
                    if STARTING_HAND_MARKER in line:
                        match = HAND_NUMBER_PATTERN.search(line)
                        if match and int(match.group(1)) == current_hand_num:
                            # Save raw lines in chronological order (reverse them)
                            all_hands_raw.append(list(reversed(current_hand_lines)))
                            
                            in_hand = False
                            current_hand_lines = []
                            current_hand_num = None
    except FileNotFoundError:
        print(f"Error: File '{csv_file}' not found.")
    except OSError as exc:
        print(f"Error reading file '{csv_file}': {exc}")
    
    return hands, all_hands_raw


def parse_starting_stacks(all_hands_raw: List[List[str]]) -> Dict[int, Dict]:
    """
    Initialize complete data structure from all_hands_raw.
    Creates skeleton with all players, starting stacks, and default values.
    
    Args:
        all_hands_raw: List of hands, each hand is a list of lines in chronological order
    
    Returns:
        Dict keyed by hand_number with complete initialized structure
    """
    hands_data = {}
    
    for hand_lines in all_hands_raw:
        hand_number = None
        player_stacks_line = None
        
        # Find hand number and player stacks line
        for line in hand_lines:
            # Extract hand number from starting line
            if STARTING_HAND_MARKER in line and hand_number is None:
                match = HAND_NUMBER_PATTERN.search(line)
                if match:
                    hand_number = int(match.group(1))
            
            # Find player stacks line
            if PLAYER_STACKS_MARKER in line:
                player_stacks_line = line
                break
        
        # Skip if we couldn't find required data
        if hand_number is None or player_stacks_line is None:
            continue
        
        # Parse player stacks
        players = {}
        matches = PLAYER_STACK_PATTERN.findall(player_stacks_line)
        
        for seat_num, player_name, stack in matches:
            # Clean player name by removing " @" suffix
            clean_name = player_name.replace(' @', '')
            
            players[clean_name] = {
                'position_number': int(seat_num),
                'starting_stack': float(stack),
                'position': DEFAULT_POSITION,
                'went_all_in': False,
                'initiated_all_in': False,
                'showed_hand': DEFAULT_SHOWDOWN_HAND,
                'run_twice': False,
                'won_first_run': False,
                'won_second_run': False,
                'first_run_hand': DEFAULT_SHOWDOWN_HAND,
                'second_run_hand': DEFAULT_SHOWDOWN_HAND
            }
        
        # Store hand data
        hands_data[hand_number] = {
            'hand_number': hand_number,
            'table_size': len(players),
            'players': players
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
        'run_twice', 'won_first_run', 'won_second_run',
        'first_run_hand', 'second_run_hand'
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


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python 1B2PokerHandParser.py <cleaned_csv_file> [output_csv]")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT_FILE
    # Ensure output filename starts with "3" per naming convention
    if not output_file.startswith('3'):
        output_file = '3' + output_file.lstrip('1234567890')
    
    print(f"Parsing hands from {csv_file}...")
    
    # Phase 1: Collect raw data
    hands, all_hands_raw = parse_hands_from_csv(csv_file)
    
    print(f"\nCollected {len(all_hands_raw)} hands as raw data")
    
    # Phase 2: Initialize data structure
    hands_data = parse_starting_stacks(all_hands_raw)
    
    print(f"Initialized {len(hands_data)} hands with player data")
    
    if hands_data:
        # Export dictionary to txt file (ensure it starts with "3")
        if output_file.endswith('.csv'):
            txt_output = output_file.replace('.csv', '_structure.txt')
            # Ensure output filename starts with "3"
            if not txt_output.startswith('3'):
                txt_output = '3' + txt_output.lstrip('1234567890')
        else:
            txt_output = DEFAULT_TXT_OUTPUT
        export_hands_data_to_txt(hands_data, txt_output)
        
        # Show first hand as example
        first_hand_num = list(hands_data.keys())[0]
        first_hand = hands_data[first_hand_num]
        print(f"\nExample - Hand #{first_hand['hand_number']} (Table size: {first_hand['table_size']}):")
        for player_name, player_data in first_hand['players'].items():
            print(f"  {player_name} (Seat #{player_data['position_number']}):")
            print(f"    Stack: ${player_data['starting_stack']}")
            print(f"    Position: {player_data['position']}")

