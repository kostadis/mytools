#!/usr/bin/env python3
"""
Two-pass fact-checking system for out-of-the-abyss campaign.
Uses shared library for common functionality.
"""

import sys
import os

# Add the verifier directory to the path so we can import the library
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fact_check_lib import run_two_pass_fact_checking

# Campaign-specific configuration
CAMPAIGN_STATE = "/home/kostadis/out-of-the-abyss/out-of-the-abyss/docs/campaign_state.md"
SUMMARIES_DIR = "/home/kostadis/out-of-the-abyss/out-of-the-abyss/docs/summaries/"
LEDGER_FILE = "/home/kostadis/data/fact_check_ledger_oota_two_pass.md"
CAMPAIGN_NAME = "out-of-the-abyss"

def main():
    """Main entry point for out-of-the-abyss fact-checking."""
    run_two_pass_fact_checking(
        campaign_state_path=CAMPAIGN_STATE,
        summaries_dir=SUMMARIES_DIR,
        ledger_file=LEDGER_FILE,
        campaign_name=CAMPAIGN_NAME,
        progress_interval=50  # Progress every 50 claims for larger OOTA document
    )

if __name__ == "__main__":
    main()