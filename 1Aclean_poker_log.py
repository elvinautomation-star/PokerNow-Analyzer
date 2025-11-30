#!/usr/bin/env python3
"""
PokerNow Log Cleaner

This script cleans up PokerNow CSV log files by:
1. Removing rows containing specific phrases that clutter the log
2. Cleaning up usernames by removing session IDs (e.g., "username @ sessionid" -> "username")

Usage:
    python clean_poker_log.py input.csv -o output.csv
"""

import csv
import argparse
import os
import re


def clean_username(text):
    """
    Remove session IDs from usernames.
    Converts "username @ sessionid" to "username @".
    
    Args:
        text (str): Text containing potential username @ sessionid patterns
    
    Returns:
        str: Text with session IDs removed
    """
    # Replace "username @ sessionid" with "username @"
    # Pattern matches: space @ space followed by alphanumeric/underscore/hyphen characters
    return re.sub(r' @ [A-Za-z0-9_-]+', ' @', text)


def clean_poker_log(input_file, output_file=None):
    """
    Clean PokerNow CSV log by removing rows with specific phrases and cleaning usernames.
    
    Args:
        input_file (str): Path to input CSV file
        output_file (str): Path to output CSV file. If None, creates 
                          'input_cleaned.csv' in same directory
    
    Returns:
        tuple: (rows_removed, total_rows)
    """
    # Phrases to filter out (case-insensitive)
    filter_phrases = [
        "Game Config Changes",
        "requested a seat",
        "the admin",
        "The player",
        "Your hand is",
        "The game"
    ]
    
    # Generate output filename if not provided
    if output_file is None:
        base_name = os.path.splitext(input_file)[0]
        output_file = f"{base_name}_cleaned.csv"
    
    rows_kept = []
    rows_removed = 0
    total_rows = 0
    
    # Read input CSV
    with open(input_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)  # Read header
        rows_kept.append(header)
        
        # Process each row
        for row in reader:
            total_rows += 1
            
            # Clean usernames in the row
            cleaned_row = [clean_username(cell) for cell in row]
            
            # Check if row contains any filter phrase (case-insensitive)
            row_text = ','.join(cleaned_row).lower()
            should_remove = any(phrase.lower() in row_text for phrase in filter_phrases)
            
            if should_remove:
                rows_removed += 1
            else:
                rows_kept.append(cleaned_row)
    
    # Write cleaned CSV
    with open(output_file, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerows(rows_kept)
    
    return rows_removed, total_rows


def main():
    parser = argparse.ArgumentParser(
        description='Clean PokerNow CSV log by removing clutter phrases'
    )
    parser.add_argument(
        'input_file',
        help='Path to input PokerNow CSV log file'
    )
    parser.add_argument(
        '-o', '--output',
        dest='output_file',
        help='Path to output cleaned CSV file (default: input_cleaned.csv)'
    )
    
    args = parser.parse_args()
    
    # Check if input file exists
    if not os.path.exists(args.input_file):
        print(f"Error: Input file '{args.input_file}' not found.")
        return 1
    
    # Clean the log
    print(f"Cleaning '{args.input_file}'...")
    rows_removed, total_rows = clean_poker_log(args.input_file, args.output_file)
    
    output_file = args.output_file or f"{os.path.splitext(args.input_file)[0]}_cleaned.csv"
    
    # Print summary
    print(f"\nCleaning complete!")
    print(f"  Total rows processed: {total_rows}")
    print(f"  Rows removed: {rows_removed}")
    print(f"  Rows kept: {total_rows - rows_removed}")
    print(f"  Output saved to: {output_file}")
    
    return 0


if __name__ == '__main__':
    exit(main())

