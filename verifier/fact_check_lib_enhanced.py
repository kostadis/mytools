#!/usr/bin/env python3
"""
Enhanced fact-checking library with support for multiple citation formats.
Adds Hillsfar-style (ChNN) citation format support alongside standard [ch X / X.XX].
"""

import re
import os

def extract_claims(content):
    """Extract ALL claims with citations (supports multiple formats)"""
    claims = []
    
    # Pattern 1: Bold claims "- **Title** — description [ch X / X.XX]"
    bold_pattern = r'^- \*\*(.+?)\*\* — (.+?)\.?\s*\[([^\]]+)\]'
    
    # Pattern 2: Non-bold claims "- description [ch X / X.XX]" 
    non_bold_pattern = r'^-\s+(.+?)\.?\s*\[([^\]]+)\]'
    
    # Pattern 3: Hillsfar-style claims with (ChNN) format inside bold text
    hillsfar_bold_pattern = r'^- \*\*(.+?\(Ch(\d+)\).+?)\*\*'
    hillsfar_non_bold_pattern = r'^-\s+(.+?\(Ch(\d+)\).+?)'
    
    lines = content.split('\n')
    for line_num, line in enumerate(lines):
        stripped = line.strip()
        
        # Try standard bold pattern first
        bold_match = re.match(bold_pattern, stripped)
        if bold_match:
            title = bold_match.group(1)
            description = bold_match.group(2)
            citations = bold_match.group(3)
            
            citation_list = [c.strip() for c in citations.split(';')]
            
            claims.append({
                'line_number': line_num + 1,
                'title': title,
                'description': description,
                'citations': citation_list,
                'raw_line': stripped,
                'claim_type': 'bold',
                'citation_format': 'standard'
            })
            continue
        
        # Try standard non-bold pattern
        non_bold_match = re.match(non_bold_pattern, stripped)
        if non_bold_match:
            description = non_bold_match.group(1)
            citations = non_bold_match.group(2)
            
            citation_list = [c.strip() for c in citations.split(';')]
            
            claims.append({
                'line_number': line_num + 1,
                'title': f"Claim from line {line_num + 1}",
                'description': description,
                'citations': citation_list,
                'raw_line': stripped,
                'claim_type': 'non_bold',
                'citation_format': 'standard'
            })
            continue
        
        # Try Hillsfar-style bold pattern
        hillsfar_bold_match = re.match(hillsfar_bold_pattern, stripped)
        if hillsfar_bold_match:
            title = hillsfar_bold_match.group(1)
            chapter_num = hillsfar_bold_match.group(2)
            
            # Create citation in standard format for compatibility
            citation = f"ch {chapter_num.zfill(3)} / {chapter_num.zfill(3)}.01"
            
            claims.append({
                'line_number': line_num + 1,
                'title': title,
                'description': stripped,
                'citations': [citation],
                'raw_line': stripped,
                'claim_type': 'bold',
                'citation_format': 'hillsfar',
                'original_chapter': chapter_num
            })
            continue
        
        # Try Hillsfar-style non-bold pattern
        hillsfar_non_bold_match = re.match(hillsfar_non_bold_pattern, stripped)
        if hillsfar_non_bold_match:
            description = hillsfar_non_bold_match.group(1)
            chapter_num = hillsfar_non_bold_match.group(2)
            
            # Create citation in standard format for compatibility
            citation = f"ch {chapter_num.zfill(3)} / {chapter_num.zfill(3)}.01"
            
            claims.append({
                'line_number': line_num + 1,
                'title': f"Claim from line {line_num + 1}",
                'description': description,
                'citations': [citation],
                'raw_line': stripped,
                'claim_type': 'non_bold',
                'citation_format': 'hillsfar',
                'original_chapter': chapter_num
            })
            continue
    
    return claims

def find_summary_file(chapter_num, summaries_dir):
    """Find the summary file for a given chapter number (supports both formats)"""
    ch_str = f"{int(chapter_num):03d}"
    
    # First try standard format: NNN-session-*.md
    for file in os.listdir(summaries_dir):
        if file.startswith(f"{ch_str}-session-"):
            return os.path.join(summaries_dir, file)
    
    # Try Hillsfar format: chapter_NN_*.md
    ch_num = int(chapter_num)
    for file in os.listdir(summaries_dir):
        if file.startswith(f"chapter_{ch_num:02d}_") or file.startswith(f"chapter_{ch_num}_"):
            return os.path.join(summaries_dir, file)
    
    return None

def extract_complete_section(summary_content, section_id):
    """Extract a COMPLETE section including prose, bullets, and subsections."""
    
    lines = summary_content.split('\n')
    section_lines = []
    in_section = False
    
    # Look for the exact section header pattern: ### NNN.NN
    target_pattern = re.compile(r'^###\s+' + re.escape(section_id) + r'\b')
    next_section_pattern = re.compile(r'^###\s+\d{3}\.\d{2}\b')
    
    for line in lines:
        if target_pattern.match(line.strip()):
            in_section = True
            continue
        
        if in_section:
            if next_section_pattern.match(line.strip()):
                break
            
            section_lines.append(line)
    
    return '\n'.join(section_lines).strip()

def extract_chapter_content(summary_content, chapter_num):
    """Extract content from a Hillsfar-style chapter file."""
    # For Hillsfar chapters, we'll use the entire file content as context
    # since they don't have the same section structure
    return summary_content

def get_surrounding_sections(summary_content, section_id, window=2):
    """Get sections before and after the target section for context."""
    
    lines = summary_content.split('\n')
    section_positions = []
    
    # Find all section positions
    section_pattern = re.compile(r'^###\s+(\d{3}\.\d{2})\b')
    current_section = None
    start_line = 0
    
    for i, line in enumerate(lines):
        match = section_pattern.match(line.strip())
        if match:
            if current_section is not None:
                section_positions.append((current_section, start_line, i))
            current_section = match.group(1)
            start_line = i
    
    # Add the last section
    if current_section is not None:
        section_positions.append((current_section, start_line, len(lines)))
    
    # Find target section index
    target_idx = None
    for idx, (sec_id, start, end) in enumerate(section_positions):
        if sec_id == section_id:
            target_idx = idx
            break
    
    if target_idx is None:
        return ""
    
    # Get surrounding sections within window
    start_idx = max(0, target_idx - window)
    end_idx = min(len(section_positions), target_idx + window + 1)
    
    context_lines = []
    for sec_id, start, end in section_positions[start_idx:end_idx]:
        context_lines.extend(lines[start:end])
        context_lines.append("\n---\n")  # Separator between sections
    
    return '\n'.join(context_lines).strip()

def simple_fact_check(claim, summary_file):
    """Pass 1: Simple fact checking using only local section."""
    
    with open(summary_file, 'r') as f:
        summary_content = f.read()
    
    results = []
    
    for citation in claim['citations']:
        # Handle both standard and Hillsfar citation formats
        if claim.get('citation_format') == 'hillsfar':
            # For Hillsfar, use the entire chapter content as context
            local_section = extract_chapter_content(summary_content, claim.get('original_chapter', '001'))
            section_id = "chapter"  # Dummy section ID for Hillsfar
        else:
            # Standard format parsing
            match = re.search(r'ch\s+(\d+)\s*/\s*(\d{3}\.\d{2})', citation)
            if not match:
                results.append({
                    'citation': citation,
                    'status': 'INVALID_CITATION_FORMAT',
                    'pass': 1,
                    'scope': 'invalid'
                })
                continue
                
            chapter_num = match.group(1)
            section_id = match.group(2)
            
            # Extract local section only
            local_section = extract_complete_section(summary_content, section_id)
        
        if not local_section:
            results.append({
                'citation': citation,
                'status': 'SECTION_NOT_FOUND',
                'pass': 1,
                'scope': 'local'
            })
            continue
        
        # Simple keyword matching in local section
        claim_lower = claim['description'].lower()
        section_lower = local_section.lower()
        
        found_facts = []
        missing_facts = []
        
        # Check for numbers
        numbers_in_claim = re.findall(r'\b\d+\b', claim_lower)
        for num in numbers_in_claim:
            if num in section_lower:
                found_facts.append(f"number: {num}")
            else:
                missing_facts.append(f"number: {num}")
        
        # Check for names
        common_words = {'the', 'and', 'with', 'from', 'that', 'this', 'they', 'their', 'there', 'here', 'when', 'where', 'what', 'who', 'how', 'why'}
        potential_names = re.findall(r'\b[A-Z][a-zA-Z]+\b', claim['description'])
        for name in potential_names:
            if name.lower() not in common_words and name.lower() in section_lower:
                found_facts.append(f"name: {name}")
            elif name.lower() not in common_words:
                missing_facts.append(f"name: {name}")
        
        # Check for action words
        action_words = ['killed', 'defeated', 'captured', 'rescued', 'found', 'delivered', 'received', 'paid', 'sold', 'bought']
        for action in action_words:
            if action in claim_lower and action in section_lower:
                found_facts.append(f"action: {action}")
            elif action in claim_lower:
                missing_facts.append(f"action: {action}")
        
        # Determine status based on fact matching
        total_facts = len(found_facts) + len(missing_facts)
        if total_facts == 0:
            status = 'NO_SPECIFIC_FACTS_TO_CHECK'
        elif len(found_facts) >= len(missing_facts):
            status = 'LIKELY_CORRECT'
        else:
            status = 'POTENTIALLY_INCORRECT'
        
        results.append({
            'citation': citation,
            'status': status,
            'pass': 1,
            'scope': 'local_section',
            'section_content': local_section[:500] + '...' if len(local_section) > 500 else local_section,
            'found_facts': found_facts,
            'missing_facts': missing_facts,
            'section_length': len(local_section)
        })
    
    return results

def enhanced_fact_check(claim, summary_file):
    """Pass 2: Enhanced fact checking with surrounding context."""
    
    with open(summary_file, 'r') as f:
        summary_content = f.read()
    
    results = []
    
    for citation in claim['citations']:
        # Handle both standard and Hillsfar citation formats
        if claim.get('citation_format') == 'hillsfar':
            # For Hillsfar, use the entire chapter content as context
            surrounding_context = extract_chapter_content(summary_content, claim.get('original_chapter', '001'))
            section_id = "chapter"  # Dummy section ID for Hillsfar
        else:
            # Standard format parsing
            match = re.search(r'ch\s+(\d+)\s*/\s*(\d{3}\.\d{2})', citation)
            if not match:
                continue
                
            chapter_num = match.group(1)
            section_id = match.group(2)
            
            # Get surrounding sections context (±2 sections)
            surrounding_context = get_surrounding_sections(summary_content, section_id, window=2)
        
        if not surrounding_context:
            continue
        
        # Enhanced keyword matching in surrounding context
        claim_lower = claim['description'].lower()
        context_lower = surrounding_context.lower()
        
        found_facts = []
        missing_facts = []
        
        # Check for numbers
        numbers_in_claim = re.findall(r'\b\d+\b', claim_lower)
        for num in numbers_in_claim:
            if num in context_lower:
                found_facts.append(f"number: {num}")
            else:
                missing_facts.append(f"number: {num}")
        
        # Check for names
        common_words = {'the', 'and', 'with', 'from', 'that', 'this', 'they', 'their', 'there', 'here', 'when', 'where', 'what', 'who', 'how', 'why'}
        potential_names = re.findall(r'\b[A-Z][a-zA-Z]+\b', claim['description'])
        for name in potential_names:
            if name.lower() not in common_words and name.lower() in context_lower:
                found_facts.append(f"name: {name}")
            elif name.lower() not in common_words:
                missing_facts.append(f"name: {name}")
        
        # Check for action words
        action_words = ['killed', 'defeated', 'captured', 'rescued', 'found', 'delivered', 'received', 'paid', 'sold', 'bought']
        for action in action_words:
            if action in claim_lower and action in context_lower:
                found_facts.append(f"action: {action}")
            elif action in claim_lower:
                missing_facts.append(f"action: {action}")
        
        # Determine status based on fact matching
        total_facts = len(found_facts) + len(missing_facts)
        if total_facts == 0:
            status = 'NO_SPECIFIC_FACTS_TO_CHECK'
        elif len(found_facts) >= len(missing_facts):
            status = 'LIKELY_CORRECT'
        else:
            status = 'POTENTIALLY_INCORRECT'
        
        results.append({
            'citation': citation,
            'status': status,
            'pass': 2,
            'scope': 'surrounding_context',
            'context_content': surrounding_context[:500] + '...' if len(surrounding_context) > 500 else surrounding_context,
            'found_facts': found_facts,
            'missing_facts': missing_facts,
            'context_length': len(surrounding_context)
        })
    
    return results

def create_two_pass_ledger(claims_with_results, ledger_file, campaign_name="campaign"):
    """Create the two-pass ledger showing both passes."""
    os.makedirs(os.path.dirname(ledger_file), exist_ok=True)
    
    with open(ledger_file, 'w') as f:
        f.write(f"# Two-Pass Fact-Checking Ledger for {campaign_name} campaign_state.md\n\n")
        f.write(f"Pass 1: Simple checker (local section only)\n")
        f.write(f"Pass 2: Enhanced checker (surrounding context ±2 sections)\n")
        f.write(f"Total claims analyzed: {len(claims_with_results)}\n\n")
        
        # Summary statistics
        pass1_status_counts = {}
        pass2_status_counts = {}
        upgraded_claims = 0
        
        for claim, results in claims_with_results:
            pass1_results = [r for r in results if r['pass'] == 1]
            pass2_results = [r for r in results if r['pass'] == 2]
            
            for result in pass1_results:
                status = result['status']
                pass1_status_counts[status] = pass1_status_counts.get(status, 0) + 1
            
            for result in pass2_results:
                status = result['status']
                pass2_status_counts[status] = pass2_status_counts.get(status, 0) + 1
            
            # Check if any claims were upgraded from pass 1 to pass 2
            pass1_statuses = {r['citation']: r['status'] for r in pass1_results}
            pass2_statuses = {r['citation']: r['status'] for r in pass2_results}
            
            for citation in pass1_statuses:
                if (pass1_statuses[citation] == 'POTENTIALLY_INCORRECT' and 
                    pass2_statuses.get(citation) == 'LIKELY_CORRECT'):
                    upgraded_claims += 1
        
        f.write("## Pass 1 Results (Local Section Only)\n\n")
        for status, count in sorted(pass1_status_counts.items()):
            f.write(f"- **{status}**: {count} citations\n")
        
        f.write("\n## Pass 2 Results (Surrounding Context)\n\n")
        for status, count in sorted(pass2_status_counts.items()):
            f.write(f"- **{status}**: {count} citations\n")
        
        f.write(f"\n## Claims Upgraded from Pass 1 to Pass 2: {upgraded_claims}\n\n")
        
        f.write("## Detailed Analysis by Claim\n\n")
        
        for i, (claim, results) in enumerate(claims_with_results, 1):
            f.write(f"### Claim {i} ({claim['claim_type'].replace('_', ' ')}): Line {claim['line_number']}\n\n")
            f.write(f"**Description:** {claim['description']}\n\n")
            f.write(f"**Citations:** {', '.join(claim['citations'])}\n\n")
            
            # Show citation format info for Hillsfar claims
            if claim.get('citation_format') == 'hillsfar':
                f.write(f"**Citation Format:** Hillsfar (Ch{claim.get('original_chapter', 'NN')})\n\n")
            
            # Show pass 1 results
            pass1_results = [r for r in results if r['pass'] == 1]
            if pass1_results:
                f.write("#### Pass 1 (Local Section):\n\n")
                for result in pass1_results:
                    f.write(f"**Citation:** {result['citation']} → **Status:** {result['status']}\n\n")
                    
                    if 'section_content' in result:
                        f.write(f"**Evidence (first 300 chars):**\n```\n{result['section_content'][:300]}...\n```\n\n")
                    
                    if 'found_facts' in result and result['found_facts']:
                        f.write(f"**Facts Found:** {', '.join(result['found_facts'])}\n\n")
                    
                    if 'missing_facts' in result and result['missing_facts']:
                        f.write(f"**Facts Missing:** {', '.join(result['missing_facts'])}\n\n")
            
            # Show pass 2 results if they exist
            pass2_results = [r for r in results if r['pass'] == 2]
            if pass2_results:
                f.write("#### Pass 2 (Surrounding Context):\n\n")
                for result in pass2_results:
                    f.write(f"**Citation:** {result['citation']} → **Status:** {result['status']}\n\n")
                    
                    if 'context_content' in result:
                        f.write(f"**Context (first 300 chars):**\n```\n{result['context_content'][:300]}...\n```\n\n")
                    
                    if 'found_facts' in result and result['found_facts']:
                        f.write(f"**Facts Found:** {', '.join(result['found_facts'])}\n\n")
                    
                    if 'missing_facts' in result and result['missing_facts']:
                        f.write(f"**Facts Missing:** {', '.join(result['missing_facts'])}\n\n")
            
            f.write("---\n\n")

def run_two_pass_fact_checking(campaign_state_path, summaries_dir, ledger_file, campaign_name="campaign", progress_interval=20):
    """Main two-pass fact-checking loop with configurable parameters."""
    print(f"Starting TWO-PASS fact-checking of {campaign_name} campaign_state.md claims...")
    
    # Read the campaign state file
    with open(campaign_state_path, 'r') as f:
        content = f.read()
    
    # Extract ALL claims (bold + non-bold, both formats)
    claims = extract_claims(content)
    print(f"Extracted {len(claims)} total claims for fact-checking")
    
    # Count by citation format
    standard_count = sum(1 for c in claims if c.get('citation_format') == 'standard')
    hillsfar_count = sum(1 for c in claims if c.get('citation_format') == 'hillsfar')
    print(f"  - Standard format: {standard_count} claims")
    print(f"  - Hillsfar format: {hillsfar_count} claims")
    
    # Process each claim with both passes
    claims_with_results = []
    
    for i, claim in enumerate(claims, 1):
        if i % progress_interval == 0:  # Progress indicator
            print(f"Processing claim {i}/{len(claims)}: {claim['title'][:50]}...")
        
        # Find summary file based on citation format
        if claim.get('citation_format') == 'hillsfar':
            # For Hillsfar, use the original chapter number
            chapter_num = claim.get('original_chapter', '001')
        else:
            # Standard format - extract chapter from first citation
            citation = claim['citations'][0]
            match = re.search(r'ch\s+(\d+)', citation)
            if not match:
                continue
            chapter_num = match.group(1)
        
        summary_file = find_summary_file(chapter_num, summaries_dir)
        if not summary_file:
            continue
        
        # Pass 1: Simple checker (local section only)
        pass1_results = simple_fact_check(claim, summary_file)
        
        # Check if any citations need pass 2 (were potentially incorrect in pass 1)
        needs_pass2 = any(r['status'] == 'POTENTIALLY_INCORRECT' for r in pass1_results)
        
        if needs_pass2:
            # Pass 2: Enhanced checker with surrounding context
            pass2_results = enhanced_fact_check(claim, summary_file)
            all_results = pass1_results + pass2_results
        else:
            all_results = pass1_results
        
        claims_with_results.append((claim, all_results))
    
    # Create the two-pass ledger
    create_two_pass_ledger(claims_with_results, ledger_file, campaign_name)
    print(f"\nTWO-PASS fact-checking complete. Ledger created at: {ledger_file}")
    print(f"Processed {len(claims)} claims with both simple and enhanced checking")