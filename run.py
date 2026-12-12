import os
from pathlib import Path
from datetime import date
import json
from src.scholar_tracker import ScholarTracker
from src.markdown_writer import MarkdownWriter
from src.chart_generator import ChartGenerator
from src.dashboard_generator import DashboardGenerator
from src.utils import Config, Colors
from src.snapshot import verified_record

# Load configuration
CONFIG = Config.from_file()

def print_summary():
    """Print a colored summary of today's changes."""
    history_file = "data/citation_history.json"
    changes_file = "data/daily_changes.json"

    if not os.path.exists(history_file):
        return

    with open(history_file, 'r') as f:
        history = json.load(f)

    if not history:
        return

    latest = history[-1]
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*50}{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}        CITATION TRACKER SUMMARY{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*50}{Colors.END}\n")

    # Overall stats
    print(f"{Colors.BOLD}Overall Statistics:{Colors.END}")
    print(f"  Total Citations:  {Colors.BLUE}{latest['total_citations']}{Colors.END}")
    print(f"  H-index:          {Colors.BLUE}{latest['h_index']}{Colors.END}")
    print(f"  i10-index:        {Colors.BLUE}{latest.get('i10_index', 'N/A')}{Colors.END}")
    print(f"  Total Papers:     {Colors.BLUE}{len(latest['papers'])}{Colors.END}")

    # Recent growth
    if len(history) > 1:
        prev = history[-2]
        growth = latest['total_citations'] - prev['total_citations']
        growth_color = Colors.GREEN if growth > 0 else Colors.RED if growth < 0 else ""
        print(f"  Recent Growth:    {growth_color}{'+' if growth > 0 else ''}{growth}{Colors.END}")

    # Today's changes
    if os.path.exists(changes_file):
        with open(changes_file, 'r') as f:
            daily_changes = json.load(f)
        if daily_changes:
            latest_changes = daily_changes[-1]
            if latest_changes["date"] == latest["date"]:
                increase = latest_changes['total_citations_increase']
                if increase > 0:
                    print(f"\n{Colors.BOLD}{Colors.GREEN}Changes since previous sample: +{increase} citations{Colors.END}")
                    for paper in latest_changes["papers_with_changes"]:
                        print(f"  {Colors.YELLOW}+{paper['increase']}{Colors.END} {paper['title']}")
                else:
                    print(f"\n{Colors.BOLD}{Colors.CYAN}Changes since previous sample: No new citations{Colors.END}")
            else:
                print(f"\n{Colors.BOLD}{Colors.CYAN}No data for today yet{Colors.END}")

    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*50}{Colors.END}\n")

def print_readme():
    """Print the contents of data/README.md with highlighted changes."""
    readme_path = "data/README.md"
    if not os.path.exists(readme_path):
        return

    with open(readme_path, 'r') as f:
        content = f.read()

    # Highlight sections
    lines = content.split('\n')
    for line in lines:
        if line.startswith('#'):
            print(f"{Colors.HEADER}{line}{Colors.END}")
        elif line.startswith('|'):
            cols = [c.strip() for c in line.split('|')[1:-1]]
            if '+' in line and any('+-' in col for col in cols):
                # Highlight positive changes
                print(f"{Colors.GREEN}{line}{Colors.END}")
            elif 'Recent Citation Growth' in line or "Changes since previous sample" in line:
                print(f"{Colors.YELLOW}{line}{Colors.END}")
            else:
                print(line)
        elif '- Total Citations Increase:' in line or ('citations:' in line and '+' in line and not 'Total' in line):
            print(f"{Colors.GREEN}{line}{Colors.END}")
        else:
            print(line)
    print()

def main() -> int:
    # Check if config is properly set
    if not CONFIG.is_valid():
        print("Error: Please set your Google Scholar ID in config.json")
        print("Find your ID at: https://scholar.google.com/citations?user=YOUR_ID")
        return 1

    # Initialize tracker with configuration
    tracker = ScholarTracker(
        author_id=CONFIG.author_id,
        author_query=CONFIG.author_query,
        scraper_api_key=CONFIG.scraper_api_key,
        use_free_proxy=CONFIG.use_free_proxy,
        max_retries=CONFIG.max_retries,
        retry_delay=CONFIG.retry_delay,
    )

    # Update citation history
    snapshot = None
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        snapshot = event.get("inputs", {}).get("snapshot")
    if snapshot:
        record = verified_record(json.loads(snapshot), CONFIG.author_id)
        updated = tracker.save_observation(record)
    else:
        updated = tracker.update_history()
    if not updated:
        print("Failed to update citation history")
        return 1

    latest = json.loads(Path(tracker.data_file).read_text())[-1]
    if latest["date"] != date.today().isoformat():
        print("No fresh citation snapshot")
        return 1

    print("Successfully updated citation history")
    # Generate charts
    chart_gen = ChartGenerator(
        data_file="data/citation_history.json",
        output_dir="data"
    )
    chart_gen.generate_charts()
    print("Successfully generated charts")
    # Generate interactive dashboard
    dashboard_gen = DashboardGenerator(
        history_file="data/citation_history.json",
        output_file="data/dashboard.html",
    )
    if not dashboard_gen.generate_dashboard():
        return 1
    print("Successfully generated dashboard")
    # Initialize markdown writer
    writer = MarkdownWriter(
        data_file="data/citation_history.json",
        output_file="data/citations.md"
    )
    # Generate reports
    success = all([
        writer.generate_markdown(),
        writer.generate_data_readme()
    ])
    if success:
        print("Successfully generated all reports")
    else:
        print("Failed to generate some reports")
        return 1

    snapshot = {"author_id": CONFIG.author_id, **latest}
    if CONFIG.author_id:
        verified_record(snapshot, CONFIG.author_id)
    Path("data/latest.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")
    print_summary()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
