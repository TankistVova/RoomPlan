"""Run all services, or one service: python run.py geometry."""
import argparse
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICES = {'geometry': 8001, 'materials': 8002, 'cost': 8003}

def main():
    parser = argparse.ArgumentParser(description='RoomPlan local services')
    parser.add_argument('service', nargs='?', choices=['all', *SERVICES], default='all')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    selected = SERVICES if args.service == 'all' else {args.service: SERVICES[args.service]}
    for name, port in selected.items():
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1', port)) == 0:
                print(f'Port {port} is busy. Stop the previous RoomPlan instance or another application.')
                return 1
    processes = []
    try:
        for name, port in selected.items():
            processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', f'services.{name}:app', '--host', '127.0.0.1', '--port', str(port)], cwd=ROOT))
        print('\nRoomPlan 2.0\nGeometry & windows: http://127.0.0.1:8001\nMaterials: http://127.0.0.1:8002\nCost: http://127.0.0.1:8003\nAPI docs: /docs on each service\nPress Ctrl+C to stop.\n', flush=True)
        if not args.no_browser:
            pending = set(selected.values())
            for _ in range(75):
                for port in list(pending):
                    with socket.socket() as sock:
                        if sock.connect_ex(('127.0.0.1', port)) == 0:
                            webbrowser.open(f'http://127.0.0.1:{port}')
                            pending.remove(port)
                if not pending:
                    break
                if any(p.poll() is not None for p in processes):
                    raise RuntimeError('A service failed to start. See the error above.')
                time.sleep(.2)
        while all(p.poll() is None for p in processes):
            time.sleep(.4)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

if __name__ == '__main__':
    sys.exit(main())
