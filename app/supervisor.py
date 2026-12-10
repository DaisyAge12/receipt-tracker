import signal,subprocess,sys,time
commands=[[sys.executable,'-m','uvicorn','app:api','--host','0.0.0.0','--port','8080'],[sys.executable,'-m','worker'],[sys.executable,'-m','review_mcp']]
children=[];running=True
def stop(*_):
 global running
 running=False
signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
try:
 for cmd in commands:children.append(subprocess.Popen(cmd))
 while running:
  if any(p.poll() is not None for p in children):running=False
  time.sleep(1)
finally:
 for p in children:
  if p.poll() is None:p.terminate()
 for p in children:
  try:p.wait(timeout=8)
  except subprocess.TimeoutExpired:p.kill()
