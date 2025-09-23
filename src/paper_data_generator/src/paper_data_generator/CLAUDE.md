# CLAUDE.md

This file provides technical guidance to Claude Code (claude.ai/code) when working with the VIS Paper Tracker codebase.

## Project Overview

This is an IEEE VIS 2025 paper availability tracker that searches for academic papers across multiple sources (arXiv, Semantic Scholar) and maintains an incremental index of their online availability with timestamps and abstracts.

**For user documentation and usage instructions, see [README.md](README.md)**

## Technical Implementation Notes

### Command Line Interface
The script uses argparse for command-line arguments with the following key options:
- `--scrape`: Web scraping functionality
- `--add-papers`: Load papers from JSON file
- `--update`: Search for papers online
- `--report`: Generate status report
- `--log-file`: Enable detailed logging
- `--debug`: Enable debug-level logging

### Data Structures
Papers are represented using the PaperInfo dataclass with fields for title, authors, session, paper_type, URLs, abstracts, and tracking metadata.

## Architecture

### Core Components

1. **PaperInfo Dataclass**: Tracks each paper's metadata, discovery status, URLs, and abstract
   - Status values: `not_found`, `found`, `error`
   - Source types: `arxiv`, `semantic_scholar`, or comma-separated list
   - Paper type classification: Full Paper, Short Paper, Unknown (posters are excluded)
   - Clean author lists with proper comma handling

2. **PaperSearcher Class**: Main orchestrator that:
   - Manages persistent storage in `paper_tracking_data/` directory
   - Implements search across multiple academic sources
   - Maintains rate limiting (1.5 seconds between requests)
   - Generates both JSON index and CSV exports
   - **Web Scraping**: Automatically fetches papers from IEEE VIS 2025 website
   - **Logging**: Optional detailed logging to file with statistics and progress tracking

### Data Flow

1. **Web Scraping** (optional): Fetch papers directly from IEEE VIS 2025 website with session names and paper types (posters excluded)
2. **Paper Loading**: Papers are loaded from JSON files or existing index
3. **Author Cleaning**: Remove double commas and normalize author lists
4. **Search Process**: Each paper is searched across sources in priority order (arXiv first, then Semantic Scholar)
5. **Discovery Tracking**: First discovery dates are recorded when papers are initially found
6. **Abstract Storage**: Longest abstract version is kept if found on multiple sources
7. **Persistence**: Data persists in `paper_index.json` and `paper_availability.csv`
8. **Logging** (optional): Detailed status reports are generated with paper type and session statistics

### Search Implementation

- **arXiv Search**: Uses XML API with title-based queries, supports partial title matching
- **Semantic Scholar**: REST API with author-assisted matching for better precision
- **Title Matching**: Fuzzy matching with 70% threshold using word overlap ratio
- **Web Scraping**: Uses BeautifulSoup4 to parse IEEE VIS 2025 HTML, extracts titles, authors, sessions, and paper types with proper UTF-8 encoding

## Key Files

- `vis_paper_tracker.py`: Main script with all search and tracking logic
- `vis2025_papers.json`: Input file with IEEE VIS 2025 paper list (290 papers with sessions and types)
- `paper_tracking_data/paper_index.json`: Persistent tracking database (auto-saved every 10 searches)
- `paper_tracking_data/paper_availability.csv`: Export for data analysis
- Log files (optional): Detailed tracking status and statistics

## Project Structure

The repository maintains a clean structure with only essential files:
- No duplicate JSON variants (cleaned up during development)
- Single source of truth for paper data (`vis2025_papers.json`)
- Separate live tracking database (`paper_tracking_data/`)
- Standard Python project layout with requirements.txt and .gitignore

## Rate Limits and API Considerations

- Default 1.5 second delay between API requests
- arXiv API: No authentication required, 15-second timeout
- Semantic Scholar: No API key needed for basic search, returns top 5 results
- IEEE VIS 2025 website: No authentication needed for scraping

## Dependencies

Install required Python packages:
```bash
pip3 install beautifulsoup4 requests
```

## Error Handling

The script continues processing even if individual paper searches fail, logging errors but not stopping the batch process. Failed searches retain their previous status in the index. All errors are logged with timestamps when using the `--log-file` option.

## Development Notes

### Recent Improvements (2025)
- Added web scraping capability with BeautifulSoup4
- Implemented paper type detection (Full/Short, posters excluded)
- Enhanced session name capture from HTML
- Added author list cleaning to remove double commas
- Integrated comprehensive logging with statistics
- Improved error handling and rate limiting
- **Fixed critical bug**: Sample papers no longer interfere with user data
- **Fixed persistence bug**: Papers now properly save to disk after adding
- **Fixed encoding issues**: Proper UTF-8 handling and character replacement in web scraping
- **Added incremental saving**: Progress saved every 10 papers during updates to prevent data loss
- **Improved progress tracking**: Shows counters and only searches unfound papers for efficiency