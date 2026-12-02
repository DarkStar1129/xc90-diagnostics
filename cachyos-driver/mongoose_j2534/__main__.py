"""CLI: ABI validation or explicit adapter-only version and voltage probe."""
import argparse
from dataclasses import asdict
import json
import sys
from . import Driver, J2534Error, __version__
from .abi import validate_layout, SIGNATURES
from .core import DEFAULT_LIBRARY
from .health import acceptance


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', default=DEFAULT_LIBRARY, help='absolute trusted native .so path')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('abi', help='Python layout only; no native library or hardware access')
    sub.add_parser('exports', help='load trusted .so and verify exports; no adapter calls')
    probe = sub.add_parser('probe', help='open selected adapter, read firmware/API and voltage, close; no CAN channel')
    probe.add_argument('--device', required=True)
    probe.add_argument('--adapter-only', action='store_true', required=True, help='confirm OBD disconnected and no other client running')
    args = p.parse_args(argv)
    try:
        result = {'sdk_version': __version__, 'command': args.command, 'abi': validate_layout()}
        if args.command != 'abi':
            driver = Driver(args.library)
            result.update(library=driver.library, exports=len(SIGNATURES), acceptance=acceptance())
            if args.command == 'probe':
                with driver.open(args.device) as dev:
                    result['version'] = asdict(dev.read_version())
                    result['battery_mv'] = dev.read_battery_mv()
                result['closed'] = True
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, RuntimeError, ValueError, AttributeError) as exc:
        error = {'sdk_version': __version__, 'command': args.command, 'error': str(exc), 'notes': getattr(exc,'__notes__',[])}
        if isinstance(exc, J2534Error):
            error.update(operation=exc.operation, status=exc.status, status_name=exc.status_name, detail=exc.detail)
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 1

if __name__ == '__main__': sys.exit(main())
