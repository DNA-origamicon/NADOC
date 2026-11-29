"""Create a separate evidence catalog without rewriting a qualified numeric table."""
import argparse
from pathlib import Path

from backend.library.corner_lookup_sources import catalog_for_table, load_catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--table', type=Path, default=Path('.development-artifacts/corner-lookup/table'))
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/corner-lookup/sources.json'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--id', default='square-45-90-bp100')
    args = parser.parse_args()
    if args.output.exists():
        catalog = load_catalog(args.output, root=args.root)
    else:
        catalog = catalog_for_table(args.table, root=args.root, table_id=args.id)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x') as stream:
            stream.write(catalog.model_dump_json(indent=2))
        catalog = load_catalog(args.output, root=args.root)
    print(f'{len(catalog.candidates())} atomistic candidates; '
          f'{len(catalog.candidates(engine="oxDNA"))} with passing oxDNA evidence. No geometry promoted.')


if __name__ == '__main__':
    main()
