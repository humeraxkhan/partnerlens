"""One command to create the data, check it, build the database and the PDFs."""

from . import generate, quality, reports


def main():
    rows, planted = generate.generate()
    kept, issues = quality.build_database()
    pdfs = reports.write_reports()
    print(f"Raw rows: {rows}   Clean rows loaded: {kept}")
    print(f"Planted issues: {planted}   Issues found: {len(issues)}")
    print(f"Quarterly reports written: {pdfs}")


if __name__ == "__main__":
    main()
