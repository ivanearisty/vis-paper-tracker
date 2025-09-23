import argparse
import csv
import json
import os

from paper_analyzer.analyzer import Paper, PaperAnalyzer
from paper_analyzer.importer import to_numpy


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze VIS paper data")
    parser.add_argument("--force", action="store_true", help="Regenerate data from scratch")
    parser.add_argument(
        "--no-update",
        action="store_true",
        help="Do not fetch online availability; only seed if missing",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Print a simple author analysis report",
    )
    parser.add_argument(
        "--ml-analysis",
        action="store_true",
        help="Generate ML relevance scores for papers and create enhanced outputs",
    )
    args = parser.parse_args()

    data = to_numpy(force=args.force, update_if_missing=not args.no_update)

    if args.ml_analysis:
        generate_ml_enhanced_outputs()
    elif args.report:
        try:
            from paper_data_generator.analyze_authors import (
                analyze_authorship,
                generate_author_report,
                load_paper_data,
            )
            from paper_data_generator.api import get_out_dir

            papers = load_paper_data(str(get_out_dir()))
            analysis = analyze_authorship(papers)
            generate_author_report(analysis, top_n=20)
        except Exception:
            pass
    else:
        try:
            shape = getattr(data, "shape", None)
            if shape:
                pass
            else:
                pass
        except Exception:
            pass

def generate_ml_enhanced_outputs() -> None:
    """Generate enhanced outputs with ML relevance scores."""
    try:
        from paper_data_generator.api import get_out_dir, load_index_data

        paper_data = load_index_data()
        out_dir = get_out_dir()

        cache_file = out_dir / "ml_scores_cache.json"

        api_key = os.getenv("GOOGLE_API_KEY")

        # Check if API key is available
        if not api_key:

            while True:
                choice = input("\nContinue with MOCK MODE? (y/n): ").lower().strip()
                if choice in ["y", "yes"]:
                    mock_mode = True
                    break
                if choice in ["n", "no"]:
                    return
        else:
            mock_mode = False

        analyzer = PaperAnalyzer(model_name="gemini-2.5-flash", cache_file=str(cache_file), mock_mode=mock_mode)
        enhanced_data = {}
        results = []


        successful_analyses = 0
        failed_analyses = 0
        cached_analyses = 0

        for i, (title, paper_info) in enumerate(paper_data.items(), 1):

            paper = Paper(
                id=i,
                title=title,
                abstract=paper_info.get("abstract", ""),
                authors=paper_info.get("authors", ""),
            )

            cache_key = analyzer._get_cache_key(paper)
            was_cached = cache_key in analyzer.cache

            result = analyzer.analyze_paper(paper)

            if result.score >= 0:
                if was_cached:
                    cached_analyses += 1
                else:
                    successful_analyses += 1
            else:
                failed_analyses += 1

            enhanced_paper_info = paper_info.copy()
            enhanced_paper_info["ml_relevance_score"] = result.score
            enhanced_data[title] = enhanced_paper_info

            results.append({
                "title": title,
                "authors": paper_info.get("authors", ""),
                "session": paper_info.get("session", ""),
                "award": paper_info.get("award", ""),
                "paper_type": paper_info.get("paper_type", ""),
                "first_found_date": paper_info.get("first_found_date", ""),
                "last_checked_date": paper_info.get("last_checked_date", ""),
                "urls": ",".join(paper_info.get("urls", [])) if isinstance(paper_info.get("urls"), list) else paper_info.get("urls", ""),
                "abstract": paper_info.get("abstract", ""),
                "source_type": paper_info.get("source_type", ""),
                "status": paper_info.get("status", ""),
                "ml_relevance_score": result.score,
            })

            # Progress summary every 10 papers
            if i % 10 == 0:
                pass

        enhanced_json_path = out_dir / "paper_index_with_ml_scores.json"
        with open(enhanced_json_path, "w", encoding="utf-8") as f:
            json.dump(enhanced_data, f, indent=2, ensure_ascii=False)

        enhanced_csv_path = out_dir / "paper_availability_with_ml_scores.csv"
        with open(enhanced_csv_path, "w", newline="", encoding="utf-8") as f:
            if results:
                writer = csv.DictWriter(f, fieldnames=results[0].keys())
                writer.writeheader()
                writer.writerows(results)


        # Print summary statistics
        scores = [r["ml_relevance_score"] for r in results if r["ml_relevance_score"] >= 0]
        if scores:
            sum(scores) / len(scores)
            high_ml_papers = [r for r in results if r["ml_relevance_score"] > 0.7]
            [r for r in results if 0.4 <= r["ml_relevance_score"] <= 0.7]
            [r for r in results if 0 <= r["ml_relevance_score"] < 0.4]


            if high_ml_papers:
                high_ml_papers.sort(key=lambda x: x["ml_relevance_score"], reverse=True)
                for i, paper in enumerate(high_ml_papers[:10], 1):
                    pass

    except Exception:
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
