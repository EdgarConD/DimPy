"""Command line calculator: dimensa "80 kg * 9.81 m/s^2" --to N"""
import argparse
import json
import sys

from . import __version__
from .calculator import calculate, list_units


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog='dimensa', description="Calculate with physical units.",
        epilog='Example: dimensa "0.5 * m * v^2" --to kJ --var m="1200 kg" --var v="90 km/h"')
    parser.add_argument('--version', action='version', version=f'dimensa {__version__}')
    parser.add_argument('expression', nargs='?', help='for example "80 kg * 9.81 m/s^2"')
    parser.add_argument('--to', metavar='UNIT', help="unit of the result")
    parser.add_argument('--var', metavar='NAME=VALUE', action='append', default=[],
                        help="value of a variable; can be repeated")
    parser.add_argument('--json', action='store_true', help="print the result as JSON")
    parser.add_argument('--latex', action='store_true', help="print it as a LaTeX equation")
    parser.add_argument('--units', action='store_true', help="list units, constants and functions")
    args = parser.parse_args(argv)

    if args.units:
        print(json.dumps(list_units(), indent=2, ensure_ascii=False))
        return 0
    if args.expression is None:
        parser.error("an expression is needed")

    variables = {}
    for item in args.var:
        name, separator, value = item.partition('=')
        if not separator:
            parser.error(f"--var needs NAME=VALUE, not '{item}'")
        variables[name.strip()] = value

    result = calculate(args.expression, args.to, variables, latex=args.latex)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result['ok']:
        print(result['latex'] if args.latex else result['result'])
    else:
        hint = f". {result['hint']}" if result['hint'] else ""
        print(f"Error: {result['message']}{hint}", file=sys.stderr)
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
