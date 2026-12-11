"""The supported operator entry point. Demo is fully offline."""
from __future__ import annotations
import argparse
import asyncio
import functools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import sys
from .config import Config
from .contracts import CollectionError
from .engine import Collector
from .evidence import EvidenceStore
from .profiles import capabilities
from . import __version__


async def run_collector(config, output, factory, mode):
    collector = Collector(config, output, factory, mode=mode)
    loop = asyncio.get_running_loop()
    installed = []
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, lambda: asyncio.create_task(collector.cancel()))
            installed.append(signum)
        except (NotImplementedError, RuntimeError):
            pass  # asyncio.run handles KeyboardInterrupt on Windows.
    try:
        report = await collector.run()
        print(json.dumps({'snapshot_id': report['snapshot']['id'],
                          'status': report['snapshot']['status'],
                          'counts': report['snapshot']['counts'],
                          'output': str(Path(output).resolve()),
                          'inspector': str((Path(output) / 'index.html').resolve())}, indent=2))
        return 0 if report['snapshot']['status'] == 'complete' else 2
    finally:
        for signum in installed:
            loop.remove_signal_handler(signum)
        collector.close()


def serve(output: Path, port: int):
    # Only the local viewer is served. No network-action or filesystem API exists.
    html = (output / 'index.html').read_bytes()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ('/', '/index.html'):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(html)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(html)
        def log_message(self, fmt, *args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    print(f'Inspector: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog='atlas-collect', description='Evidence-led network collection. Start with the offline demo.')
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', required=True)
    demo = commands.add_parser('demo', help='Run authored synthetic devices through the real collection pipeline; no network')
    demo.add_argument('--output', type=Path, default=Path('runs/demo'))
    demo.add_argument('--platform', choices=('iosxe', 'iosxr'), default='iosxe',
                      help='Choose the authored platform scenario (default: iosxe)')
    plan = commands.add_parser('plan', help='Validate scope and settings without any connection')
    plan.add_argument('--config', type=Path, required=True)
    collect = commands.add_parser('collect', help='Collect configured literal IP addresses over trusted SSH')
    collect.add_argument('--config', type=Path, required=True)
    collect.add_argument('--output', type=Path, required=True)
    collect.add_argument('--live', action='store_true', help='Explicitly enable device connections')
    commands.add_parser('capabilities', help='Show exact implemented and unqualified platform boundaries')
    verify = commands.add_parser('verify', help='Check artifact hashes against the frozen manifest')
    verify.add_argument('--output', type=Path, required=True)
    explain = commands.add_parser('explain', help='Verify a saved snapshot and explain recorded command/model decisions; no network')
    explain.add_argument('--output', type=Path, required=True)
    explain.add_argument('--address', help='Select one literal device address from the saved snapshot')
    inspect = commands.add_parser('inspect', help='Open the saved offline inspector on loopback')
    inspect.add_argument('--output', type=Path, required=True)
    inspect.add_argument('--port', type=int, default=8765)
    args = parser.parse_args(argv)
    try:
        if args.command == 'demo':
            # Expected demo outcome is partial: one deliberately unsupported device.
            if args.platform == 'iosxr':
                from .demo_xr import demo_config, session_factory
                config = demo_config()
            else:
                from .demo import demo_config, session_factory
                config = demo_config(collect_vrf_routes=True)
            # Bind the chosen fixture family to resume metadata, independently
            # of configuration equality and package identity.
            return asyncio.run(run_collector(config, args.output, session_factory,
                                             'synthetic-replay-' + args.platform))
        if args.command == 'capabilities':
            print(json.dumps(capabilities(), indent=2))
            return 0
        if args.command == 'plan':
            config = Config.load(args.config)
            print(json.dumps({'seeds': config.seeds, 'scope': {'include': config.scope.include, 'exclude': config.scope.exclude},
                              'max_devices': config.scope.max_devices, 'max_depth': config.scope.max_depth,
                              'concurrency': config.concurrency, 'config_hash': config.digest, 'connections_opened': 0}, indent=2))
            return 0
        if args.command == 'collect':
            if not args.live:
                raise CollectionError('live_flag_required')
            config = Config.load(args.config)
            config.require_live()
            from .transport import SSHSession
            password = os.environ.get(config.password_env)
            if not password and not config.client_keys:
                raise CollectionError('credential_required')
            factory = lambda address: SSHSession(address, config.username, Path(config.known_hosts), password=password,
                client_keys=list(config.client_keys), port=config.port,
                command_timeout=config.command_timeout, idle_timeout=config.idle_timeout,
                connect_timeout=config.connect_timeout, max_bytes=config.max_bytes, max_pages=config.max_pages)
            return asyncio.run(run_collector(config, args.output, factory, 'live-ssh'))
        if args.command == 'verify':
            result = EvidenceStore(args.output).verify()
            print(json.dumps(result, indent=2))
            return 0 if result['ok'] else 1
        if args.command == 'explain':
            from .explain import explain_snapshot
            print(json.dumps(explain_snapshot(args.output, address=args.address), indent=2))
            return 0
        if args.command == 'inspect':
            if not 0 <= args.port <= 65535:
                raise CollectionError('invalid_port')
            serve(args.output.resolve(), args.port)
            return 0
    except CollectionError as exc:
        print(json.dumps({'error': exc.reason}), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'error': 'invalid_input_or_local_io', 'type': type(exc).__name__}), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 1
