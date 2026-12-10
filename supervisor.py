"""Runs API, worker and MCP in one container; streams all logs to Docker."""
import os,sys,time,signal,logging,subprocess
logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO'),format='%(asctime)s %(levelname)s supervisor %(message)s')
log=logging.getLogger('supervisor');children=[];running=True
def stop(*_):
    global running
    running=False
    for p in children:
        if p.poll() is None:p.terminate()
signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
services={'api':[sys.executable,'-m','uvicorn','api:app','--host','0.0.0.0','--port','8080'], 'worker':[sys.executable,'-u','worker.py'], 'mcp':[sys.executable,'-u','review_mcp.py']}
for name,cmd in services.items():
    p=subprocess.Popen(cmd,cwd='/app',env={**os.environ,'PYTHONUNBUFFERED':'1'},stdout=None,stderr=None)
    children.append(p);log.info('service=%s status=started pid=%s',name,p.pid)
try:
    while running:
        for name,p in zip(services,children):
            if p.poll() is not None:
                log.error('service=%s status=exited code=%s',name,p.returncode);running=False;break
        time.sleep(2)
finally:
    stop()
    for p in children:
        try:p.wait(timeout=8)
        except subprocess.TimeoutExpired:p.kill()
log.info('supervisor=stopped')
if any(p.returncode for p in children):sys.exit(1)
