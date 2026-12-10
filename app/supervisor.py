"""Single container, three isolated child processes with coordinated shutdown."""
import os, signal, subprocess, sys, time
commands = [
    [sys.executable, '-m', 'uvicorn', 'app:api', '--host', '0.0.0.0', '--port', '8080'],
    [sys.executable, '-m', 'worker'],
    [sys.executable, '-m', 'review_mcp'],
]
children = []
running = True
def shutdown(sig, frame):
    global running
    running = False
signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)
try:
    for command in commands:
        children.append(subprocess.Popen(command))
    while running:
        for child in children:
            if child.poll() is not None:
                print(f'Child exited: pid={child.pid} code={child.returncode}', flush=True)
                running = False
                break
        time.sleep(1)
finally:
    for child in children:
        if child.poll() is None: child.terminate()
    for child in children:
        try: child.wait(timeout=8)
        except subprocess.TimeoutExpired: child.kill()
