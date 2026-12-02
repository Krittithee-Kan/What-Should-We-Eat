"""Validate a catalog without changing application data.

python -m scripts.check_map_data /path/to/data/folder-or-json-or-sqlite
"""
import argparse
import json
from app.map.catalog import Catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path')
    args = parser.parse_args()
    catalog = Catalog(args.path)
    rows = catalog.rows.values()
    print(json.dumps({'accepted_restaurants': len(catalog.rows),
                      'menu_items': sum(len(r['menu_items']) for r in rows),
                      'demo_restaurants': sum(r['is_demo'] for r in rows),
                      'rejected': catalog.rejected}, ensure_ascii=False, indent=2))
    return 1 if catalog.rejected else 0


if __name__ == '__main__':
    raise SystemExit(main())
