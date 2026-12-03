"""CLI: ABI validation or explicit adapter-only version and voltage probe.

Acceptance mode (--package and --package-sha256): environment check, pinned package, installed SDK and library
are verified before the native library is loaded; the loaded mapping is verified before any adapter open; the
identity is checked again before open and after close. Any failure exits non-zero and is reported."""
import argparse
from dataclasses import asdict
import json
import sys
from . import Driver, J2534Error, __version__
from . import health, provenance
from .abi import validate_layout, SIGNATURES
from .core import DEFAULT_LIBRARY


class AcceptanceFailure(RuntimeError):
    pass


def summary(args, check, *, completed, required, problem=None, adapter_tested=False):
    """The same four-part acceptance result as mongoose-health (environment, provenance, operation, outcome)."""
    if check is None:
        mode, reasons = 'development', ['no trusted package reference (development run)']
    else:
        report = check.report(required)
        mode = 'acceptance'
        reasons = [f"{r['stage']}/{r['code']}: {r['detail']}" for r in report['reasons']]
        if not report['eligible'] and not reasons:
            reasons = ['required provenance checkpoints did not all run']
    environment = check.environment if check is not None else health.acceptance()  # the one the check used
    return health.acceptance_summary(args.command, environment, mode, reasons, completed, problem,
                                     adapter_tested=adapter_tested)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', default=DEFAULT_LIBRARY, help='absolute trusted native .so path')
    p.add_argument('--package', help='acceptance mode: absolute path of the retained makepkg package archive')
    p.add_argument('--package-sha256', help='acceptance mode: package SHA-256 recorded at build time')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('abi', help='Python layout only; no native library or hardware access')
    sub.add_parser('exports', help='load trusted .so and verify exports; no adapter calls')
    probe = sub.add_parser('probe', help='open selected adapter, read firmware/API and voltage, close; no CAN channel')
    probe.add_argument('--device', required=True)
    probe.add_argument('--adapter-only', action='store_true', required=True, help='confirm OBD disconnected and no other client running')
    args = p.parse_args(argv)
    if (args.package is None) != (args.package_sha256 is None):
        p.error('--package and --package-sha256 must be given together')
    result = {'sdk_version': __version__, 'command': args.command, 'abi': validate_layout()}
    check = None
    attempted_open = False
    required = provenance.STAGES if args.command == 'probe' else provenance.STAGES[:2]

    def gate(stage, ok, message):
        if not ok:
            raise AcceptanceFailure(message)

    try:
        if args.command != 'abi':
            if args.package is not None:
                check = health.acceptance_check(args.package, args.package_sha256, args.library)
                gate('preload', check.preload(), 'pre-load verification failed; native library not loaded')
            driver = Driver(args.library)
            result.update(library=driver.library, exports=len(SIGNATURES))
            if check is not None:
                gate('postload', check.postload(), 'loaded library not verified; adapter not opened')
            if args.command == 'probe':
                if check is not None:
                    gate('before_open', check.before_open(), 'library identity changed; adapter not opened')
                attempted_open = True
                try:
                    with driver.open(args.device) as dev:
                        result['version'] = asdict(dev.read_version())
                        result['battery_mv'] = dev.read_battery_mv()
                    result['closed'] = True
                finally:
                    if check is not None and not check.after_close():
                        result['closed_but_unverified'] = True
                if result.get('closed_but_unverified'):
                    raise AcceptanceFailure('library identity changed during the run; not acceptance evidence')
            result['provenance'] = check.report(required) if check else provenance.development_report()
            result['acceptance'] = summary(args, check, completed=True, required=required, adapter_tested=attempted_open)
            if check is not None and not result['acceptance']['passed']:
                raise AcceptanceFailure('acceptance verification incomplete')
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, RuntimeError, ValueError, AttributeError) as exc:
        error = {'sdk_version': __version__, 'command': args.command, 'error': str(exc), 'notes': getattr(exc,'__notes__',[])}
        if isinstance(exc, J2534Error):
            error.update(operation=exc.operation, status=exc.status, status_name=exc.status_name, detail=exc.detail)
        if check is not None:
            error['provenance'] = check.report(required)
        if args.command != 'abi':
            error['acceptance'] = summary(args, check, completed=False, required=required,
                                          problem=type(exc).__name__, adapter_tested=attempted_open)
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 1

if __name__ == '__main__': sys.exit(main())
