import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "analysis"))

from charts import draw_all
from model import args, build_tables, clean, run_sql, save_tables
from report import write_report


def main():
    options = args()
    apps, audit, missing = clean(options.input, options.as_of)
    market, tables, portfolios = build_tables(apps, audit, missing)
    result_path = options.output / "results"
    result_path.mkdir(parents=True, exist_ok=True)
    audit["sql_checks"] = run_sql(market, tables, result_path)
    save_tables(tables, audit, result_path)
    draw_all(market, tables, audit, portfolios, options.output / "figures")
    report = write_report(tables, audit, options.output, options.font)
    print(f"{audit['eligible_apps']:,} eligible apps · {audit['sql_checks']} SQL queries · {report}")


if __name__ == "__main__":
    main()
