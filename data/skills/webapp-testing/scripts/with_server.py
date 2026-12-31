#!/usr/bin/env python3
"""
Start one or more servers, wait for them to be ready, run a command, then clean up.

Usage:
    # Single server
    python3 scripts/with_server.py --server "npm run dev" --port 5173 -- python3 automation.py
    python3 scripts/with_server.py --server "npm start" --port 3000 -- python3 test.py

    # Multiple servers
    python3 scripts/with_server.py \
      --server "cd backend && python3 server.py" --port 3000 \
      --server "cd frontend && npm run dev" --port 5173 \
      -- python3 test.py
"""

import argparse
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time


def is_server_ready(port, timeout=30):
    """Wait for server to be ready by polling the port."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return True
        except (socket.error, ConnectionRefusedError):
            time.sleep(0.5)
    return False


def _log_tail(log, limit=2000):
    """The end of a server's output, for a failure message."""
    try:
        log.seek(0)
        return log.read().decode("utf-8", errors="replace")[-limit:].strip()
    except (OSError, ValueError):
        return ""


def main():
    parser = argparse.ArgumentParser(description="Run command with one or more servers")
    parser.add_argument("--server", action="append", dest="servers", required=True, help="Server command (can be repeated)")
    parser.add_argument("--port", action="append", dest="ports", type=int, required=True, help="Port for each server (must match --server count)")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout in seconds per server (default: 30)")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Command to run after server(s) ready")

    args = parser.parse_args()

    # Remove the '--' separator if present
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]

    if not args.command:
        print("Error: No command specified to run")
        sys.exit(1)

    # Parse server configurations
    if len(args.servers) != len(args.ports):
        print("Error: Number of --server and --port arguments must match")
        sys.exit(1)

    servers = []
    for cmd, port in zip(args.servers, args.ports):
        servers.append({"cmd": cmd, "port": port})

    server_processes = []
    server_logs = []

    try:
        # Start all servers first so they boot alongside each other.
        for i, server in enumerate(servers):
            print(f"Starting server {i+1}/{len(servers)}: {server['cmd']}")

            # Output goes to a file, not a pipe: nothing drains a pipe, and a
            # chatty dev server fills it and blocks. start_new_session gives
            # the shell its own process group, so cleanup can kill the server
            # it launched rather than the shell alone.
            log = tempfile.TemporaryFile()
            process = subprocess.Popen(
                server["cmd"],
                shell=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            server_processes.append(process)
            server_logs.append(log)

        for i, server in enumerate(servers):
            print(f"Waiting for server on port {server['port']}...")
            if not is_server_ready(server["port"], timeout=args.timeout):
                tail = _log_tail(server_logs[i])
                detail = f"\n--- server output ---\n{tail}" if tail else ""
                raise RuntimeError(
                    f"Server failed to start on port {server['port']} "
                    f"within {args.timeout}s{detail}"
                )
            print(f"Server ready on port {server['port']}")

        print(f"\nAll {len(servers)} server(s) ready")

        # Run the command
        print(f"Running: {' '.join(args.command)}\n")
        result = subprocess.run(args.command)
        sys.exit(result.returncode)

    finally:
        # Clean up all servers, their process groups included.
        print(f"\nStopping {len(server_processes)} server(s)...")
        for i, process in enumerate(server_processes):
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=5)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            print(f"Server {i+1} stopped")
        for log in server_logs:
            log.close()
        print("All servers stopped")


if __name__ == "__main__":
    main()
