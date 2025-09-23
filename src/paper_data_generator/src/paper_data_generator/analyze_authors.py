#!/usr/bin/env python3
"""
VIS Paper Tracker - Author Analysis Script

Analyzes authorship data from tracked papers to provide insights into
author productivity and collaboration patterns.

Authors: Claudio Silva & Claude
License: MIT License
Version: 1.0.0
Date: 2025
"""

import json
import csv
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import re
try:
    import matplotlib.pyplot as plt #noqa: F401
    import numpy as np
    MATPLOTLIB_AVAILABLE = True
    NUMPY_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    NUMPY_AVAILABLE = False
    try:
        import numpy as np #noqa: F401
        NUMPY_AVAILABLE = True
    except ImportError:
        pass


def load_paper_data(data_dir: str = "paper_tracking_data") -> dict:
    """Load paper data from the tracking database."""
    index_file = Path(data_dir) / "paper_index.json"

    if not index_file.exists():
        print(f"Error: {index_file} not found. Run the tracker first to generate data.")
        return {}

    with open(index_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def clean_author_name(name: str) -> str:
    """Clean and normalize author names."""
    # Remove extra whitespace and common suffixes
    name = name.strip()
    # Remove common academic suffixes (but keep the name readable)
    name = re.sub(r'\s+(Jr\.?|Sr\.?|III|IV|PhD|Ph\.D\.?)$', '', name, flags=re.IGNORECASE)
    # Normalize spacing
    name = re.sub(r'\s+', ' ', name)
    return name


def parse_authors(author_string: str) -> list:
    """Parse author string into individual author names."""
    if not author_string:
        return []

    # Split by common separators
    authors = re.split(r'[,&]|\sand\s', author_string)

    # Clean each author name
    cleaned_authors = []
    for author in authors:
        clean_name = clean_author_name(author)
        if clean_name and len(clean_name) > 2:  # Filter out initials or very short names
            cleaned_authors.append(clean_name)

    return cleaned_authors


def analyze_authorship(papers: dict) -> dict:
    """Analyze authorship patterns in the paper data."""
    author_counts = Counter()
    author_papers = defaultdict(list)
    collaboration_data = defaultdict(set)
    paper_type_counts = defaultdict(Counter)

    total_papers = 0
    papers_with_authors = 0

    for title, paper_data in papers.items():
        if not isinstance(paper_data, dict):
            continue

        total_papers += 1
        authors_str = paper_data.get('authors', '')
        paper_type = paper_data.get('paper_type', 'unknown')

        if authors_str:
            papers_with_authors += 1
            authors = parse_authors(authors_str)

            for author in authors:
                author_counts[author] += 1
                author_papers[author].append(title)
                paper_type_counts[author][paper_type] += 1

                # Track collaborations
                for other_author in authors:
                    if other_author != author:
                        collaboration_data[author].add(other_author)

    return {
        'author_counts': author_counts,
        'author_papers': author_papers,
        'collaboration_data': collaboration_data,
        'paper_type_counts': paper_type_counts,
        'total_papers': total_papers,
        'papers_with_authors': papers_with_authors
    }


def generate_author_report(analysis: dict, top_n: int = 20) -> str:
    """Generate a comprehensive author analysis report."""
    author_counts = analysis['author_counts']
    collaboration_data = analysis['collaboration_data']
    paper_type_counts = analysis['paper_type_counts']

    report = []
    report.append("VIS 2025 Author Analysis Report")
    report.append("=" * 40)
    report.append(f"Total papers analyzed: {analysis['total_papers']}")
    report.append(f"Papers with author data: {analysis['papers_with_authors']}")
    report.append(f"Unique authors found: {len(author_counts)}")
    report.append("")

    # Top authors by paper count
    report.append(f"TOP {top_n} AUTHORS BY PAPER COUNT")
    report.append("-" * 40)
    for i, (author, count) in enumerate(author_counts.most_common(top_n), 1):
        # Get paper type breakdown
        types = paper_type_counts[author]
        type_str = ", ".join([f"{ptype}: {count}" for ptype, count in types.items()])
        collaborators = len(collaboration_data[author])

        report.append(f"{i:2d}. {author}")
        report.append(f"    Papers: {count} ({type_str})")
        report.append(f"    Collaborators: {collaborators}")
        report.append("")

    # Collaboration insights
    most_collaborative = max(collaboration_data.items(), key=lambda x: len(x[1]), default=(None, set()))
    if most_collaborative[0]:
        report.append("COLLABORATION INSIGHTS")
        report.append("-" * 20)
        report.append(f"Most collaborative author: {most_collaborative[0]}")
        report.append(f"Number of collaborators: {len(most_collaborative[1])}")
        report.append("")

    # Paper type distribution for top authors
    report.append("PAPER TYPE DISTRIBUTION (Top 10 Authors)")
    report.append("-" * 45)
    for author, count in author_counts.most_common(10):
        types = paper_type_counts[author]
        report.append(f"{author}: {dict(types)}")

    return "\n".join(report)


def plot_author_histogram(analysis: dict, filename: str = "author_histogram.png", show_plot: bool = False):
    """Generate and save a histogram of papers per author."""
    if not MATPLOTLIB_AVAILABLE:
        print("Warning: matplotlib not available. Install with: pip install matplotlib")
        return False

    # Import here to ensure availability
    import matplotlib.pyplot as plt
    
    author_counts = analysis['author_counts']
    paper_counts = list(author_counts.values())

    # Create the histogram
    plt.figure(figsize=(12, 8))

    # Calculate bins - use integer bins for paper counts
    max_papers = max(paper_counts)
    bins = range(1, max_papers + 2)  # 1 to max_papers+1

    # Plot histogram
    counts, _, patches = plt.hist(paper_counts, bins=bins, alpha=0.7, color='skyblue', edgecolor='black')

    # Customize the plot
    plt.xlabel('Number of Papers', fontsize=12)
    plt.ylabel('Number of Authors', fontsize=12)
    plt.title('Distribution of Papers per Author', fontsize=14)
    
    # Set x-axis to show integer values
    plt.xticks(range(1, max_papers + 1))

    # Add statistics text box
    total_authors = len(author_counts)
    # Calculate basic statistics
    mean_papers = sum(paper_counts) / len(paper_counts)
    median_papers = sorted(paper_counts)[len(paper_counts)//2]
    
    if NUMPY_AVAILABLE:
        import numpy as np
        mean_papers = np.mean(paper_counts)
        median_papers = np.median(paper_counts)

    stats_text = f'Total Authors: {total_authors}\n'
    stats_text += f'Mean Papers/Author: {mean_papers:.2f}\n'
    stats_text += f'Median Papers/Author: {median_papers:.1f}\n'
    stats_text += f'Max Papers: {max_papers}'

    plt.text(0.98, 0.98, stats_text, transform=plt.gca().transAxes,
             verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8),
             fontsize=10)

    # Add value labels on top of bars for better readability
    for i, count in enumerate(counts):
        if count > 0:  # Only label non-zero bars
            plt.text(i + 1, float(count) + 0.1, str(int(count)),
                    ha='center', va='bottom', fontsize=9)

    plt.tight_layout()

    # Save the plot
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"Histogram saved to: {filename}")

    # Show plot if requested
    if show_plot:
        plt.show()
    else:
        plt.close()

    return True


def print_histogram_stats(analysis: dict):
    """Print detailed histogram statistics."""
    author_counts = analysis['author_counts']
    paper_counts = list(author_counts.values())

    print("\nPAPER COUNT DISTRIBUTION")
    print("-" * 25)

    # Count authors by number of papers
    count_distribution = Counter(paper_counts)

    for papers in sorted(count_distribution.keys()):
        authors = count_distribution[papers]
        percentage = (authors / len(author_counts)) * 100
        print(f"{papers} paper{'s' if papers != 1 else ''}: {authors} authors ({percentage:.1f}%)")

    # Additional statistics
    print("\nStatistics:")
    print(f"- Total authors: {len(author_counts)}")
    
    # Calculate mean and median with proper availability checks
    mean_papers = sum(paper_counts) / len(paper_counts)
    median_papers = sorted(paper_counts)[len(paper_counts)//2]
    
    if NUMPY_AVAILABLE:
        import numpy as np
        mean_papers = np.mean(paper_counts)
        median_papers = np.median(paper_counts)
    
    print(f"- Mean papers per author: {mean_papers:.2f}")
    print(f"- Median papers per author: {median_papers:.1f}")
    print(f"- Authors with 1 paper: {count_distribution[1]} ({(count_distribution[1]/len(author_counts)*100):.1f}%)")
    print(f"- Authors with 2+ papers: {len(author_counts) - count_distribution[1]} ({((len(author_counts) - count_distribution[1])/len(author_counts)*100):.1f}%)")


def save_author_csv(analysis: dict, filename: str = "author_analysis.csv"):
    """Save detailed author analysis to CSV file."""
    author_counts = analysis['author_counts']
    collaboration_data = analysis['collaboration_data']
    paper_type_counts = analysis['paper_type_counts']
    author_papers = analysis['author_papers']

    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'Author', 'Total_Papers', 'Full_Papers', 'Short_Papers',
            'Other_Papers', 'Collaborators', 'Paper_Titles'
        ])

        for author, total_count in author_counts.most_common():
            types = paper_type_counts[author]
            full_papers = types.get('full', 0)
            short_papers = types.get('short', 0)
            other_papers = total_count - full_papers - short_papers
            collaborators = len(collaboration_data[author])
            paper_titles = "; ".join(author_papers[author])

            writer.writerow([
                author, total_count, full_papers, short_papers,
                other_papers, collaborators, paper_titles
            ])


def main():
    """Main entry point for the author analysis script."""
    parser = argparse.ArgumentParser(description='Analyze VIS paper authorship data')
    parser.add_argument('--data-dir', type=str, default='paper_tracking_data',
                        help='Directory containing paper tracking data')
    parser.add_argument('--top-n', type=int, default=20,
                        help='Number of top authors to show in report')
    parser.add_argument('--csv', type=str, default='author_analysis.csv',
                        help='Output CSV filename for detailed analysis')
    parser.add_argument('--report-only', action='store_true',
                        help='Only generate report, no CSV output')
    parser.add_argument('--histogram', action='store_true',
                        help='Generate histogram of papers per author')
    parser.add_argument('--hist-file', type=str, default='author_histogram.png',
                        help='Output filename for histogram')
    parser.add_argument('--show-plot', action='store_true',
                        help='Display histogram plot interactively')
    parser.add_argument('--stats-only', action='store_true',
                        help='Only show histogram statistics, no plot')

    args = parser.parse_args()

    # Load paper data
    papers = load_paper_data(args.data_dir)
    if not papers:
        return

    # Analyze authorship
    print("Analyzing authorship data...")
    analysis = analyze_authorship(papers)

    # Generate and display report
    if not args.stats_only:
        report = generate_author_report(analysis, args.top_n)
        print(report)

    # Show histogram statistics
    if args.histogram or args.stats_only:
        print_histogram_stats(analysis)

    # Generate histogram plot
    if args.histogram and not args.stats_only:
        if MATPLOTLIB_AVAILABLE:
            plot_author_histogram(analysis, args.hist_file, args.show_plot)
        else:
            print("\nTo generate histograms, install matplotlib: pip install matplotlib")

    # Save CSV if requested
    if not args.report_only and not args.stats_only:
        save_author_csv(analysis, args.csv)
        print(f"\nDetailed analysis saved to: {args.csv}")


if __name__ == "__main__":
    main()