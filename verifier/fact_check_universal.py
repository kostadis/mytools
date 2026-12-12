#!/usr/bin/env python3
"""
Universal two-pass fact-checking system with YAML configuration.
Replaces campaign-specific scripts with a single configurable tool.
"""

import sys
import os
import yaml
import argparse

# Add the verifier directory to the path so we can import the library
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fact_check_lib_enhanced import run_two_pass_fact_checking

def load_config(config_path):
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    # Validate required fields
    required_fields = ['campaign_state', 'summaries_dir', 'ledger_file', 'campaign_name']
    missing_fields = [field for field in required_fields if field not in config]
    if missing_fields:
        raise ValueError(f"Missing required configuration fields: {missing_fields}")
    
    # Set defaults for optional fields
    config.setdefault('progress_interval', 20)
    
    return config

def main():
    """Main entry point for universal fact-checking."""
    parser = argparse.ArgumentParser(description='Two-pass fact-checking for D&D campaign documents')
    parser.add_argument('config', help='Path to YAML configuration file')
    parser.add_argument('--dry-run', action='store_true', 
                       help='Show configuration without running fact-checking')
    
    args = parser.parse_args()
    
    try:
        config = load_config(args.config)
        
        if args.dry_run:
            print("Configuration loaded successfully:")
            for key, value in config.items():
                print(f"  {key}: {value}")
            return
        
        print(f"Starting fact-checking for {config['campaign_name']} campaign...")
        
        run_two_pass_fact_checking(
            campaign_state_path=config['campaign_state'],
            summaries_dir=config['summaries_dir'],
            ledger_file=config['ledger_file'],
            campaign_name=config['campaign_name'],
            progress_interval=config.get('progress_interval', 20)
        )
        
    except FileNotFoundError as e:
        print(f"❌ Error: Configuration file not found: {e}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"❌ Error: Invalid YAML configuration: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ Error: Configuration validation failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()