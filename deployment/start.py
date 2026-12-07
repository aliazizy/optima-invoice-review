"""Start either hosted frontend, terminating child processes together."""
import os
import signal
import subprocess
import sys
import time

role = os.getenv('OPTIMA_ROLE', 'elite')
children = []
http_port = os.getenv('OPTIMA_HTTP_PORT', '8000')
ui_port = os.getenv('OPTIMA_UI_PORT', '8501')

def stop(*_):
    for child in children:
        if child.poll() is None:
            child.terminate()
    for child in children:
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
    raise SystemExit(0)

signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
common = ['--server.address', '0.0.0.0', '--server.headless', 'true',
          '--browser.gatherUsageStats', 'false', '--server.maxUploadSize', '15']
if role == 'records':
    os.environ['OPTIMA_API_URL'] = 'http://127.0.0.1:' + http_port + '/api'
    children.append(subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'apps/records.py',
                                     '--server.port', ui_port, *common]))
    children.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'deployment.gateway:app',
                                     '--host', '0.0.0.0', '--port', http_port, '--proxy-headers']))
else:
    children.append(subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'apps/elite.py',
                                     '--server.port', http_port, *common]))
while all(child.poll() is None for child in children):
    time.sleep(1)
exit_code = next((child.returncode for child in children if child.poll() is not None), 1)
for child in children:
    if child.poll() is None:
        child.terminate()
sys.exit(exit_code or 1)
