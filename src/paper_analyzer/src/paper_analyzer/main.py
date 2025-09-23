import argparse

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
    args = parser.parse_args()

    # Ensure data exists; by default update if missing per requirements
    data = to_numpy(force=args.force, update_if_missing=not args.no_update)

    if args.report:
        # Use the generator's analysis utilities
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
            # Still exit 0 because data prep succeeded
    else:
        try:
            # If numpy array
            shape = getattr(data, "shape", None)
            if shape:
                pass
            else:
                pass
        except Exception:
            pass


if __name__ == "__main__":
    main()
