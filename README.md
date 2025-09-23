# VIS Paper Tracker

A tool for tracking and analyzing IEEE VIS conference papers with ML relevance scoring.

## Overview

This project builds upon Prof. Silva's foundational work (moved to `paper_data_generator`). The `paper_analyzer` module augments the original paper data collection and processing capabilities with machine learning relevance scoring.

## Components

- **`paper_data_generator/`** - Original data collection and processing framework by Prof. Silva
- **`paper_analyzer/`** - ML-enhanced analysis layer

## Quick Start

1. Sync
```bash
uv sync --all-packages
source .venv/bin/activate
```

3. Generate ML-enhanced outputs:
```bash
python -m src.paper_analyzer.src.paper_analyzer.main --ml-analysis
```

1. Run original author analysis:
```bash
python -m src.paper_analyzer.src.paper_analyzer.main --report
```

## Outputs

The ML analysis generates enhanced datasets with relevance scores:
- `paper_index_with_ml_scores.json` - JSON format with ML scores
- `paper_availability_with_ml_scores.csv` - CSV format with ML scores
- `ml_scores_cache.json` - Cached scores for efficient re-runs

*Note: Set `GOOGLE_API_KEY` environment variable for real ML analysis, or run in mock mode for testing.*