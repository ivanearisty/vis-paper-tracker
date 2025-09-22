#!/usr/bin/env python3
"""
VIS Paper Tracker

A tool for tracking the online availability of IEEE VIS conference papers across multiple academic sources.
Currently configured for VIS 2025, but designed to be adaptable for future conferences.

Main Features:
- Automatic web scraping from IEEE VIS 2025 website
- Searches papers across multiple academic sources (arXiv, Semantic Scholar)
- Paper type classification (Full Paper, Short Paper - posters excluded)
- Session tracking and author list cleaning
- Tracks first discovery date and last checked date for each paper
- Stores paper abstracts when found
- Exports data in both JSON and CSV formats for analysis
- Supports incremental updates to avoid re-searching already found papers
- Optional detailed logging with statistics

Usage:
    python3 vis_paper_tracker.py --scrape --add-papers vis2025_papers.json --update --report

Authors: Claudio Silva & Claude
License: MIT License
Version: 1.1.0 (September 2025)
Date: 2025
"""

import json
import csv
import time
import requests
from datetime import datetime, date
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import argparse
import logging
from urllib.parse import quote_plus
import re
from bs4 import BeautifulSoup
import html

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class PaperInfo:
    """
    Data structure for tracking paper information and availability status.

    Attributes:
        title: Full paper title as it appears in the conference
        authors: Comma-separated list of author names
        session: Conference session name (e.g., "Best Papers", "Visual Design")
        award: Award designation if any (e.g., "Best Paper", "Honorable Mention")
        paper_type: Type of paper ("full", "short", "unknown" - posters are excluded from tracking)
        first_found_date: ISO date string when paper was first found online
        last_checked_date: ISO date string of most recent availability check
        urls: List of URLs where the paper has been found
        abstract: Paper abstract text (longest version if found from multiple sources)
        source_type: Comma-separated list of sources where found (arxiv, semantic_scholar)
        status: Current availability status ("not_found", "found", "error")
    """
    title: str
    authors: str
    session: str = ""
    award: str = ""
    paper_type: str = ""  # full, short, unknown (posters excluded)
    first_found_date: Optional[str] = None
    last_checked_date: Optional[str] = None
    urls: List[str] = None
    abstract: str = ""
    source_type: str = ""  # arxiv, semantic_scholar, etc.
    status: str = "not_found"  # not_found, found, error
    
    def __post_init__(self):
        """Initialize default values after dataclass construction."""
        if self.urls is None:
            self.urls = []

class PaperSearcher:
    """
    Main class for searching and tracking paper availability across academic sources.

    This class manages the complete lifecycle of paper tracking:
    - Loading existing tracking data
    - Searching for papers across multiple academic databases
    - Persisting results with timestamps
    - Generating reports on availability status

    Attributes:
        data_dir: Directory path for storing tracking data
        index_file: Path to JSON index file
        csv_file: Path to CSV export file
        papers: Dictionary mapping paper titles to PaperInfo objects
        request_delay: Seconds to wait between API requests (rate limiting)
    """

    def __init__(self, data_dir: str = "paper_tracking_data", log_file: Optional[str] = None):
        """
        Initialize the PaperSearcher with a data directory.

        Args:
            data_dir: Directory path for storing tracking data (default: "paper_tracking_data")
            log_file: Optional log file path for detailed logging
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.index_file = self.data_dir / "paper_index.json"
        self.csv_file = self.data_dir / "paper_availability.csv"
        self.log_file = log_file
        self.papers = self.load_existing_data()

        # Set up file logging if specified
        if self.log_file:
            file_handler = logging.FileHandler(self.log_file)
            file_handler.setLevel(logging.DEBUG)
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            logger.info(f"Logging to file: {self.log_file}")
        
        # Search endpoints and patterns
        self.search_configs = {
            'arxiv': {
                'url': 'http://export.arxiv.org/api/query',
                'params_template': {'search_query': 'all:"{title}"', 'max_results': 5}
            },
            'google_scholar': {
                'url': 'https://scholar.google.com/scholar',
                'params_template': {'q': '"{title}"', 'hl': 'en'}
            }
        }
        
        # Rate limiting
        self.request_delay = 1.5  # seconds between requests
        
    def load_existing_data(self) -> Dict[str, PaperInfo]:
        """
        Load existing paper tracking data from JSON index file.

        Returns:
            Dictionary mapping paper titles to PaperInfo objects.
            Returns empty dict if file doesn't exist or loading fails.
        """
        if self.index_file.exists():
            try:
                with open(self.index_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Reconstruct PaperInfo objects from stored JSON data
                    return {title: PaperInfo(**info) for title, info in data.items()}
            except Exception as e:
                logger.error(f"Error loading existing data: {e}")
                return {}
        return {}
    
    def save_data(self) -> None:
        """
        Save paper tracking data to both JSON and CSV files.

        The JSON file preserves full data structure for the tracker,
        while the CSV file enables easy analysis in spreadsheet tools.
        """
        # Save to JSON for persistent storage
        json_data = {title: asdict(paper) for title, paper in self.papers.items()}
        with open(self.index_file, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)

        # Save to CSV for easy analysis in Excel/pandas
        with open(self.csv_file, 'w', newline='', encoding='utf-8') as f:
            if self.papers:
                fieldnames = list(asdict(next(iter(self.papers.values()))).keys())
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for paper in self.papers.values():
                    row = asdict(paper)
                    # Convert URL list to semicolon-separated string for CSV
                    row['urls'] = '; '.join(row['urls'])
                    writer.writerow(row)

    def fetch_vis2025_page(self) -> Optional[str]:
        """
        Fetch the IEEE VIS 2025 papers list page.

        Returns:
            HTML content of the page, or None if fetch fails.
        """
        url = "https://ieeevis.org/year/2025/info/program/papers_list"
        try:
            logger.info(f"Fetching VIS 2025 papers from {url}")
            response = requests.get(url, timeout=30, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; VIS2025PaperTracker/1.0)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Charset': 'utf-8'
            })
            response.raise_for_status()

            # Force UTF-8 encoding and handle common encoding issues
            response.encoding = 'utf-8'
            html_content = response.text

            # Fix common HTML entity encoding issues
            html_content = html_content.replace('â\x80\x9c', '"')  # Left double quote
            html_content = html_content.replace('â\x80\x9d', '"')  # Right double quote
            html_content = html_content.replace('â\x80\x99', "'")  # Right single quote
            html_content = html_content.replace('â\x80\x93', '–')  # En dash
            html_content = html_content.replace('â\x80\x94', '—')  # Em dash

            return html_content
        except Exception as e:
            logger.error(f"Failed to fetch VIS 2025 papers page: {e}")
            return None

    def clean_author_list(self, authors: str) -> str:
        """
        Clean up author list by removing HTML entities, fixing punctuation, and normalizing separators.

        Args:
            authors: Raw author string from HTML

        Returns:
            Cleaned author string
        """
        # Decode HTML entities
        authors = html.unescape(authors).strip()

        # Remove trailing punctuation
        authors = re.sub(r'[,;.]$', '', authors)

        # Fix double commas and extra spaces
        authors = re.sub(r',\s*,', ',', authors)
        authors = re.sub(r'\s+', ' ', authors)

        # Normalize separators
        authors = authors.replace(' & ', ', ').replace(' and ', ', ')

        # Remove any remaining double commas after normalization
        authors = re.sub(r',\s*,', ',', authors)

        return authors.strip()

    def clean_existing_authors(self) -> int:
        """
        Clean author lists in all existing papers to fix double commas and formatting issues.

        Returns:
            Number of papers that had their author lists cleaned
        """
        cleaned_count = 0
        for paper in self.papers.values():
            original_authors = paper.authors
            cleaned_authors = self.clean_author_list(paper.authors)
            if original_authors != cleaned_authors:
                paper.authors = cleaned_authors
                cleaned_count += 1
                logger.debug(f"Cleaned authors for '{paper.title[:50]}...': '{original_authors}' -> '{cleaned_authors}'")

        if cleaned_count > 0:
            logger.info(f"Cleaned author lists for {cleaned_count} papers")
            self.save_data()  # Save the cleaned data

        return cleaned_count

    def determine_paper_type(self, session_name: str, title: str) -> str:
        """
        Determine paper type based on session name and title patterns.

        Args:
            session_name: Name of the conference session
            title: Paper title (currently unused but kept for future enhancement)

        Returns:
            Paper type string: "short", "full", "poster", "workshop", "tutorial", or "unknown"
            Note: Posters are filtered out during scraping and not tracked
        """
        session_lower = session_name.lower()
        # title_lower kept for potential future use in classification

        if "short" in session_lower or "short paper" in session_lower:
            return "short"
        elif "poster" in session_lower:
            return "poster"
        elif "workshop" in session_lower:
            return "workshop"
        elif "tutorial" in session_lower:
            return "tutorial"
        elif "panel" in session_lower:
            return "panel"
        else:
            return "full"

    def scrape_vis2025_papers(self) -> List[PaperInfo]:
        """
        Scrape papers directly from the IEEE VIS 2025 website.

        Returns:
            List of PaperInfo objects scraped from the website.
        """
        html_content = self.fetch_vis2025_page()
        if not html_content:
            return []

        papers = []
        soup = BeautifulSoup(html_content, 'html.parser')

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Find all headers and paper paragraphs for context-aware parsing
        headers = soup.find_all(['h1', 'h2', 'h3', 'h4'])
        paper_paragraphs = soup.find_all('p')

        # Create a mapping of elements to their positions for better context detection
        # This allows us to find the most recent header before each paper paragraph
        all_elements = soup.find_all(['h1', 'h2', 'h3', 'h4', 'p'])
        element_positions = {elem: i for i, elem in enumerate(all_elements)}

        current_session = ""
        current_award = ""
        current_paper_type = "full"

        for p in paper_paragraphs:
            # Find the most recent header before this paragraph to establish context
            p_position = element_positions.get(p, float('inf'))

            most_recent_header = None
            most_recent_position = -1

            # Scan backwards through headers to find the closest preceding one
            for header in headers:
                h_position = element_positions.get(header, -1)
                if h_position < p_position and h_position > most_recent_position:
                    most_recent_header = header
                    most_recent_position = h_position

            # Update session context from the most recent header
            if most_recent_header:
                header_text = most_recent_header.get_text(strip=True)
                logger.debug(f"Found header: {header_text}")

                # Extract session information and paper type from header
                current_session = header_text
                current_paper_type = self.determine_paper_type(header_text, "")

                # Parse award information from header text
                if "Best Paper" in header_text:
                    current_award = "Best Paper"
                elif "Honorable Mention" in header_text:
                    current_award = "Honorable Mention"
                else:
                    current_award = ""

            # Look for papers in the format: <strong>Title</strong><br/>by Authors
            strong_tag = p.find('strong')
            if strong_tag:
                # Get the full text of the paragraph
                full_text = p.get_text()

                # Extract title from strong tag
                raw_title = strong_tag.get_text(strip=True)

                # Look for "by Authors" pattern after the title
                by_match = re.search(r'by\s+(.+?)(?:\n|$)', full_text, re.IGNORECASE | re.DOTALL)
                if by_match:
                    raw_authors = by_match.group(1).strip()

                    # Clean up title
                    title = html.unescape(raw_title).strip()
                    title = re.sub(r'^["\'""]|["\'""]$', '', title)  # Remove quotes

                    # Extract award from title if present
                    award_in_title = current_award
                    if "[Honorable Mention]" in title:
                        award_in_title = "Honorable Mention"
                        title = title.replace("[Honorable Mention]", "").strip()
                    elif "[Best Paper]" in title:
                        award_in_title = "Best Paper"
                        title = title.replace("[Best Paper]", "").strip()

                    # Clean up authors
                    authors = self.clean_author_list(raw_authors)

                    # Determine paper type for this specific paper
                    paper_type = self.determine_paper_type(current_session, title)

                    # Skip posters - we only track full and short papers
                    if paper_type == "poster":
                        logger.debug(f"Skipping poster: {title[:50]}...")
                        continue

                    # Validate this looks like a real paper
                    if (len(title) > 10 and len(authors) > 3 and
                        len(title.split()) >= 3 and
                        not any(skip in title.lower() for skip in ['session', 'award', 'tuesday', 'wednesday', 'thursday', 'friday'])):

                        logger.debug(f"Found paper: {title[:50]}... in session: {current_session}")

                        papers.append(PaperInfo(
                            title=title,
                            authors=authors,
                            session=current_session,
                            award=award_in_title,
                            paper_type=paper_type,
                            last_checked_date=str(date.today())
                        ))

        # Remove duplicates based on title similarity
        unique_papers = []
        for paper in papers:
            is_duplicate = False
            for existing in unique_papers:
                if self.titles_match(paper.title, existing.title, threshold=0.8):
                    is_duplicate = True
                    break
            if not is_duplicate:
                unique_papers.append(paper)

        logger.info(f"Scraped {len(unique_papers)} unique papers from VIS 2025 website")

        # Log summary by paper type and session
        type_counts = {}
        session_counts = {}
        for paper in unique_papers:
            type_counts[paper.paper_type] = type_counts.get(paper.paper_type, 0) + 1
            session_counts[paper.session] = session_counts.get(paper.session, 0) + 1

        logger.info(f"Paper types: {type_counts}")
        logger.info(f"Found {len(session_counts)} sessions")

        return unique_papers

    def save_scraped_papers_to_json(self, papers: List[PaperInfo], filename: str = "vis2025_papers.json") -> None:
        """
        Save scraped papers to JSON file.

        Args:
            papers: List of PaperInfo objects to save
            filename: Output filename (default: vis2025_papers.json)
        """
        papers_data = [asdict(paper) for paper in papers]

        # Remove tracking fields that aren't needed in the input file
        for paper_data in papers_data:
            paper_data.pop('first_found_date', None)
            paper_data.pop('last_checked_date', None)
            paper_data.pop('urls', None)
            paper_data.pop('abstract', None)
            paper_data.pop('source_type', None)
            paper_data.pop('status', None)

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(papers_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved {len(papers)} papers to {filename}")

    def extract_vis2025_papers(self, html_content: str) -> List[PaperInfo]:
        """
        Extract paper information from IEEE VIS 2025 website using regex patterns.

        Args:
            html_content: Raw HTML content from the VIS 2025 website

        Returns:
            List of PaperInfo objects extracted from the HTML

        Note:
            This is a legacy method kept for compatibility. The main scraping
            logic now uses BeautifulSoup in scrape_vis2025_papers().
        """
        papers = []
        
        # This is a simplified parser - you might need to adjust based on the actual HTML structure
        # The VIS 2025 page has papers listed with titles and authors
        
        # Define regex patterns to extract paper information from HTML
        # This method is not currently used but kept for potential web scraping
        paper_patterns = [
            # Pattern for quoted titles: "Title" by Authors
            r'"([^"]+)"\s+by\s+([^"]+?)(?=\s+[A-Z]|\s*$)',
            # Pattern for unquoted titles: Title by Authors
            r'([A-Z][^"]+?)\s+by\s+([^"]+?)(?=\s+[A-Z]|\s*$)',
        ]

        for pattern in paper_patterns:
            matches = re.finditer(pattern, html_content)
            for match in matches:
                title = match.group(1).strip()
                authors = match.group(2).strip()

                # Basic validation: title should be substantial and not contain 'by' at start
                if len(title) > 10 and 'by' not in title.lower()[:10]:
                    papers.append(PaperInfo(
                        title=title,
                        authors=authors,
                        last_checked_date=str(date.today())
                    ))
        
        return papers
    
    def load_vis2025_papers_from_file(self, filepath: str) -> List[PaperInfo]:
        """
        Load papers from a file (JSON or TXT format).

        Args:
            filepath: Path to the file containing paper information.
                     JSON files should contain a list of paper dictionaries.
                     TXT files should have one paper per line as "Title by Authors".

        Returns:
            List of PaperInfo objects loaded from the file.
        """
        papers = []
        file_path = Path(filepath)
        
        if file_path.suffix.lower() == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for item in data:
                    papers.append(PaperInfo(**item))
        else:
            # Assume text format: one paper per line as "Title by Authors"
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and ' by ' in line:
                        parts = line.split(' by ', 1)
                        if len(parts) == 2:
                            papers.append(PaperInfo(
                                title=parts[0].strip(),
                                authors=parts[1].strip(),
                                last_checked_date=str(date.today())
                            ))
        
        return papers
    
    def search_arxiv(self, title: str) -> Tuple[bool, str, str]:
        """
        Search for a paper on arXiv using its title.

        Args:
            title: The paper title to search for

        Returns:
            Tuple of (found, url, abstract) where:
            - found: Boolean indicating if paper was found
            - url: arXiv URL if found, empty string otherwise
            - abstract: Paper abstract if found, empty string otherwise
        """
        try:
            # Clean up title for better search - remove special characters
            clean_title = re.sub(r'[^\w\s]', ' ', title)
            # Use first 10 words to avoid overly specific searches
            search_terms = ' '.join(clean_title.split()[:10])

            params = {
                'search_query': f'ti:"{search_terms}" OR all:"{title}"',
                'max_results': 5
            }

            response = requests.get(
                'http://export.arxiv.org/api/query',
                params=params,
                timeout=15
            )
            response.raise_for_status()
            
            # Parse XML response
            import xml.etree.ElementTree as ET
            root = ET.fromstring(response.text)
            
            # Look for entries
            entries = root.findall('.//{http://www.w3.org/2005/Atom}entry')
            
            for entry in entries:
                entry_title = entry.find('.//{http://www.w3.org/2005/Atom}title')
                entry_summary = entry.find('.//{http://www.w3.org/2005/Atom}summary')
                entry_id = entry.find('.//{http://www.w3.org/2005/Atom}id')
                
                if entry_title is not None:
                    # Simple title matching (could be improved)
                    if self.titles_match(title, entry_title.text):
                        url = entry_id.text if entry_id is not None else ""
                        abstract = entry_summary.text.strip() if entry_summary is not None else ""
                        return True, url, abstract
            
            return False, "", ""
            
        except Exception as e:
            logger.error(f"Error searching arXiv for '{title}': {e}")
            return False, "", ""
    
    def titles_match(self, title1: str, title2: str, threshold: float = 0.7) -> bool:
        """
        Check if two titles match using fuzzy string similarity.

        Args:
            title1: First title to compare
            title2: Second title to compare
            threshold: Minimum similarity ratio (0.0 to 1.0) to consider a match

        Returns:
            True if the titles match above the threshold, False otherwise
        """
        # Normalize titles by removing punctuation and converting to lowercase
        t1 = re.sub(r'[^\w\s]', '', title1.lower())
        t2 = re.sub(r'[^\w\s]', '', title2.lower())
        
        # Simple word overlap ratio
        words1 = set(t1.split())
        words2 = set(t2.split())
        
        if not words1 or not words2:
            return False
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union >= threshold
    
    def search_semantic_scholar(self, title: str, authors: str = "") -> Tuple[bool, str, str]:
        """
        Search for a paper on Semantic Scholar using title and optional authors.

        Args:
            title: The paper title to search for
            authors: Comma-separated author names to improve search accuracy

        Returns:
            Tuple of (found, url, abstract) where:
            - found: Boolean indicating if paper was found
            - url: Semantic Scholar URL if found, empty string otherwise
            - abstract: Paper abstract (truncated to 1000 chars) if found, empty otherwise
        """
        try:
            # Clean up title by removing special characters
            clean_title = re.sub(r'[^\w\s]', ' ', title)

            # Use Semantic Scholar API
            search_query = clean_title
            if authors:
                # Extract first author's last name
                first_author = authors.split(',')[0].split('&')[0].strip()
                author_parts = first_author.split()
                if author_parts:
                    search_query += f" {author_parts[-1]}"

            params = {
                'query': search_query,
                'fields': 'title,abstract,url,paperId',
                'limit': 5
            }

            response = requests.get(
                'https://api.semanticscholar.org/graph/v1/paper/search',
                params=params,
                timeout=15
            )

            if response.status_code == 200:
                data = response.json()
                papers = data.get('data', [])

                for paper_data in papers:
                    if self.titles_match(title, paper_data.get('title', '')):
                        url = f"https://www.semanticscholar.org/paper/{paper_data.get('paperId', '')}"
                        abstract = paper_data.get('abstract', '')
                        return True, url, abstract[:1000] if abstract else ""

            return False, "", ""

        except Exception as e:
            logger.debug(f"Error searching Semantic Scholar for '{title}': {e}")
            return False, "", ""

    def search_paper_online(self, paper: PaperInfo) -> PaperInfo:
        """
        Search for a paper across multiple academic sources.

        Searches are performed in priority order (arXiv first, then Semantic Scholar).
        Updates the paper's status, URLs, abstract, and timestamps based on findings.

        Args:
            paper: PaperInfo object to search for

        Returns:
            Updated PaperInfo object with search results
        """
        today = str(date.today())
        paper.last_checked_date = today

        # Try different search sources in priority order
        sources = [
            ('arxiv', self.search_arxiv(paper.title)),
            ('semantic_scholar', self.search_semantic_scholar(paper.title, paper.authors))
        ]

        for source_name, (found, url, abstract) in sources:
            if found:
                if paper.status != "found":
                    paper.first_found_date = today
                    logger.info(f"Found new paper on {source_name}: {paper.title[:60]}...")

                paper.status = "found"
                if not paper.source_type:
                    paper.source_type = source_name
                else:
                    paper.source_type = f"{paper.source_type},{source_name}"

                if url and url not in paper.urls:
                    paper.urls.append(url)
                if abstract and len(paper.abstract) < len(abstract):
                    paper.abstract = abstract

                # If we found it on arXiv, that's usually the best source, so break
                if source_name == 'arxiv':
                    break

        if paper.status == "not_found":
            logger.debug(f"Paper not found: {paper.title[:60]}...")

        return paper
    
    def update_all_papers(self) -> None:
        """
        Update availability status for all tracked papers.

        Iterates through all papers, searches for each one online,
        and saves results after all searches complete.
        Includes rate limiting to avoid overwhelming APIs.
        """
        logger.info(f"Checking {len(self.papers)} papers for availability...")

        papers_to_check = [(title, paper) for title, paper in self.papers.items() if paper.status == "not_found"]
        total_papers = len(papers_to_check)

        for i, (title, paper) in enumerate(papers_to_check, 1):
            # Log progress with truncated title for readability
            logger.info(f"Checking ({i}/{total_papers}): {title[:50]}...")
            updated_paper = self.search_paper_online(paper)
            self.papers[title] = updated_paper

            # Save progress every 10 papers to avoid losing work
            if i % 10 == 0 or i == total_papers:
                self.save_data()
                logger.debug(f"Progress saved after {i} papers")

            # Rate limiting to respect API usage policies
            time.sleep(self.request_delay)

        logger.info("Update complete!")
    
    def add_papers_from_list(self, paper_list: List[Dict]) -> None:
        """
        Add papers from a list of dictionaries to the tracking index.

        Only adds papers that aren't already being tracked.

        Args:
            paper_list: List of dictionaries with paper information.
                       Each dict should have at minimum 'title' and 'authors' keys.
        """
        added_count = 0
        for paper_data in paper_list:
            title = paper_data['title']
            # Skip if already tracking this paper
            if title not in self.papers:
                self.papers[title] = PaperInfo(**paper_data)
                logger.info(f"Added new paper: {title}")
                added_count += 1

        # Save data to disk if any papers were added
        if added_count > 0:
            self.save_data()
    
    def get_availability_stats(self) -> Dict:
        """
        Calculate statistics about paper availability.

        Returns:
            Dictionary containing:
            - total_papers: Total number of papers tracked
            - found: Number of papers found online
            - not_found: Number of papers not yet found
            - found_percentage: Percentage of papers found
            - found_by_date: Dict mapping dates to number of papers found on each date
        """
        total = len(self.papers)
        found = sum(1 for p in self.papers.values() if p.status == "found")
        not_found = total - found

        # Aggregate papers by their discovery date
        found_by_date = {}
        for paper in self.papers.values():
            if paper.first_found_date:
                date_str = paper.first_found_date
                found_by_date[date_str] = found_by_date.get(date_str, 0) + 1
        
        # Stats by paper type
        type_stats = {}
        for paper in self.papers.values():
            paper_type = paper.paper_type or "unknown"
            if paper_type not in type_stats:
                type_stats[paper_type] = {"total": 0, "found": 0, "not_found": 0}
            type_stats[paper_type]["total"] += 1
            if paper.status == "found":
                type_stats[paper_type]["found"] += 1
            else:
                type_stats[paper_type]["not_found"] += 1

        # Stats by session
        session_stats = {}
        for paper in self.papers.values():
            session = paper.session or "unknown"
            if session not in session_stats:
                session_stats[session] = {"total": 0, "found": 0, "not_found": 0}
            session_stats[session]["total"] += 1
            if paper.status == "found":
                session_stats[session]["found"] += 1
            else:
                session_stats[session]["not_found"] += 1

        # Source statistics
        source_stats = {}
        for paper in self.papers.values():
            if paper.status == "found" and paper.source_type:
                sources = paper.source_type.split(',')
                for source in sources:
                    source = source.strip()
                    source_stats[source] = source_stats.get(source, 0) + 1

        return {
            'total_papers': total,
            'found': found,
            'not_found': not_found,
            'found_percentage': (found / total * 100) if total > 0 else 0,
            'found_by_date': found_by_date,
            'type_stats': type_stats,
            'session_stats': session_stats,
            'source_stats': source_stats
        }

    def write_status_log(self, action: str, details: str = "") -> None:
        """
        Write a status entry to log file if logging is enabled.

        Args:
            action: Action being performed
            details: Additional details about the action
        """
        if self.log_file:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(f"{timestamp} - {action}")
                if details:
                    f.write(f" - {details}")
                f.write("\n")
    
    def generate_report(self) -> str:
        """
        Generate a comprehensive text report of paper availability status.

        Returns:
            Formatted string report with summary statistics,
            discovery timeline, and recent paper details with abstracts.
        """
        stats = self.get_availability_stats()

        report = f"""
IEEE VIS 2025 Paper Availability Report
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
========================================

SUMMARY
-------
- Total papers tracked: {stats['total_papers']}
- Papers found online: {stats['found']}
- Papers not yet available: {stats['not_found']}
- Availability rate: {stats['found_percentage']:.1f}%

PAPERS FOUND BY DATE
-------------------
"""

        for date_str, count in sorted(stats['found_by_date'].items()):
            report += f"- {date_str}: {count} papers\n"

        # Add detailed statistics
        report += f"\nPAPER TYPE BREAKDOWN\n" + "="*20 + "\n"
        for paper_type, counts in stats['type_stats'].items():
            report += f"- {paper_type}: {counts['found']}/{counts['total']} found ({counts['found']/counts['total']*100:.1f}%)\n"

        report += f"\nSOURCE BREAKDOWN\n" + "="*16 + "\n"
        for source, count in stats['source_stats'].items():
            report += f"- {source}: {count} papers\n"

        report += "\nRECENTLY FOUND PAPERS (with abstracts)\n" + "="*40 + "\n"
        # Filter for found papers and sort by discovery date (newest first)
        recent_papers = [
            (title, paper) for title, paper in self.papers.items()
            if paper.status == "found"
        ]
        recent_papers.sort(key=lambda x: x[1].first_found_date or "1900-01-01", reverse=True)

        # Display up to 15 most recently found papers with details
        for i, (title, paper) in enumerate(recent_papers[:15], 1):
            report += f"\n{i}. {title}\n"
            # Truncate long author lists for readability
            report += f"   Authors: {paper.authors[:80]}...\n" if len(paper.authors) > 80 else f"   Authors: {paper.authors}\n"
            report += f"   Type: {paper.paper_type or 'unknown'} | Session: {(paper.session or 'unknown')[:40]}...\n"
            report += f"   Found: {paper.first_found_date} on {paper.source_type}\n"
            if paper.abstract:
                # Summarize abstract to approximately 2-3 lines (50 words)
                abstract_words = paper.abstract.split()
                if len(abstract_words) > 50:
                    abstract_summary = ' '.join(abstract_words[:50]) + '...'
                else:
                    abstract_summary = paper.abstract
                report += f"   Abstract: {abstract_summary}\n"
            if paper.urls:
                report += f"   URL: {paper.urls[0]}\n"

        # List papers that haven't been found yet (if not too many)
        not_found = [(title, paper) for title, paper in self.papers.items() if paper.status == "not_found"]
        if not_found and len(not_found) <= 20:
            report += "\nPAPERS NOT YET FOUND\n" + "="*20 + "\n"
            for title, paper in not_found[:20]:
                # Truncate long titles for readability
                title_display = title[:80] + "..." if len(title) > 80 else title
                paper_type = paper.paper_type or "unknown"
                session = (paper.session or "unknown")[:30] + "..." if len(paper.session or "") > 30 else (paper.session or "unknown")
                report += f"- {title_display} [{paper_type}] ({session})\n"

        return report

def main() -> None:
    """
    Main entry point for the IEEE VIS 2025 paper tracker.

    Parses command line arguments and executes requested operations:
    - --add-papers: Load papers from a file
    - --update: Search for all tracked papers online
    - --report: Generate and display availability report
    - --data-dir: Specify custom data directory
    """
    parser = argparse.ArgumentParser(description='Track IEEE VIS 2025 paper availability')
    parser.add_argument('--update', action='store_true', help='Update all papers')
    parser.add_argument('--report', action='store_true', help='Generate status report')
    parser.add_argument('--add-papers', type=str, help='Add papers from file (JSON or TXT)')
    parser.add_argument('--scrape', action='store_true', help='Scrape papers from VIS 2025 website and save to JSON')
    parser.add_argument('--output', type=str, default='vis2025_papers.json', help='Output filename for scraped papers')
    parser.add_argument('--data-dir', type=str, default='paper_tracking_data', help='Data directory')
    parser.add_argument('--log-file', type=str, help='Log file for detailed status logging')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--clean-authors', action='store_true', help='Clean author lists in existing data to fix formatting issues')
    
    args = parser.parse_args()

    # Set debug logging if requested
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    searcher = PaperSearcher(args.data_dir, args.log_file)
    
    # Execute requested operations
    if args.scrape:
        papers = searcher.scrape_vis2025_papers()
        if papers:
            searcher.save_scraped_papers_to_json(papers, args.output)
            print(f"Successfully scraped {len(papers)} papers and saved to {args.output}")
        else:
            print("Failed to scrape papers from VIS 2025 website")

    if args.add_papers:
        papers = searcher.load_vis2025_papers_from_file(args.add_papers)
        searcher.add_papers_from_list([asdict(p) for p in papers])
        logger.info(f"Added {len(papers)} papers from {args.add_papers}")

    if args.update:
        searcher.update_all_papers()

    if args.clean_authors:
        cleaned_count = searcher.clean_existing_authors()
        print(f"Cleaned author lists for {cleaned_count} papers")

    if args.report:
        print(searcher.generate_report())

    # Initialize with sample papers only if starting completely fresh and no operations were performed
    if not any([args.update, args.report, args.add_papers, args.scrape, args.clean_authors]):
        if not searcher.papers and not searcher.index_file.exists():
            # Default sample papers from VIS 2025 Best Papers session
            sample_papers = [
                {
                    'title': '"They Aren\'t Built For Me": An Exploratory Study of Strategies for Measurement of Graphical Primitives in Tactile Graphics',
                    'authors': 'Areen Khalaila, Lane Harrison, Nam Wook Kim, & Dylan Cashman',
                    'session': 'Best Papers',
                    'award': 'Best Paper'
                },
                {
                    'title': 'ReVISit 2: A Full Experiment Life Cycle User Study Framework',
                    'authors': 'Zach Cutler, Jack Wilburn, Hilson Shrestha, Yiren Ding, Brian Bollen, Khandaker Abrar Nadib, Tingying He, Andrew McNutt, Lane Harrison, & Alexander Lex',
                    'session': 'Best Papers',
                    'award': 'Best Paper'
                },
                {
                    'title': 'Beyond Problem Solving: Framing and Problem–Solution Co-Evolution in Data Visualization Design',
                    'authors': 'Paul Parsons & Prakash Chandra Shukla',
                    'session': 'Best Papers',
                    'award': 'Best Paper'
                },
                {
                    'title': 'ConceptViz: A Visual Analytics Approach for Exploring Concepts in Large Language Models',
                    'authors': 'Haoxuan Li, Zhen Wen, Qiqi Jiang, Chenxiao Li, Yuwei Wu, Yuchen Yang, Yiyao Wang, Xiuqi Huang, Minfeng Zhu, & Wei Chen',
                    'session': 'VA for AI',
                    'award': 'Honorable Mention'
                }
            ]
            searcher.add_papers_from_list(sample_papers)
        print("Use --help for available options")
        print(f"Currently tracking {len(searcher.papers)} papers")

if __name__ == "__main__":
    main()