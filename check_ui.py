"""Local integration check. Requires Node Playwright, Chromium, Ollama and the test readers."""
from pathlib import Path
import os, subprocess, tempfile, sys
import test_app, app

def run():
    command = ["cmd.exe","/d","/c","Start.cmd"] if os.name=="nt" else [sys.executable,"studio.py"]
    if "--app" in sys.argv:
        command = [sys.executable,"app.py"]
    with tempfile.TemporaryDirectory(dir=app.ROOT) as tmp:
        subprocess.run([app.PYTHON,"-c",test_app.CREATE],cwd=tmp,check=True)
        for flags in ([sys.argv[1:]] if "--quick" in sys.argv else [sys.argv[1:],["--reopen"]]):
            with subprocess.Popen(command,cwd=app.ROOT,env=dict(os.environ,LOCALMIND_MANAGED="1",LOCALMIND_DATA=tmp),
                              stdout=subprocess.PIPE,stdin=subprocess.PIPE,text=True) as proc:
                try:
                    line=proc.stdout.readline().strip()
                    print(line,flush=True)
                    if not line.startswith("LocalMind is running at http://127.0.0.1:"):
                        raise RuntimeError("Launcher failed. Look at LocalMind.log.")
                    url=line.split()[-1]
                    subprocess.run(["node",str(app.ROOT/"check_ui.cjs"),url,*flags],cwd=tmp,check=True)
                finally:
                    proc.stdin.close()
                    proc.wait(timeout=15)
                    if proc.returncode:
                        raise RuntimeError("Launcher exited with an error")

if __name__=="__main__":
    run()
