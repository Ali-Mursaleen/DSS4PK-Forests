
"""Run Streamlit server as a subprocess and forward signals (Ctrl-C) to it.

This script launches Streamlit with the current Python interpreter so it runs
inside the project's virtualenv when invoked via `.venv/bin/python scripts/run_server.py`.
It installs handlers for SIGINT/SIGTERM and ensures the Streamlit process
(and its process group) are terminated when you press Ctrl-C.
"""

import os 
import signal 
import subprocess 
import sys 
import time 


def main ():
    env =os .environ .copy ()

    env ['PYTHONPATH']=env .get ('PYTHONPATH','.')

    cmd =[sys .executable ,'-m','streamlit','run','app.py','--server.port','8501','--server.headless','true']
    print ('Starting Streamlit with:',' '.join (cmd ))


    proc =subprocess .Popen (cmd ,env =env ,preexec_fn =os .setsid )

    def _terminate (signum ,frame ):
        print (f"Received signal {signum }; forwarding to Streamlit pid {proc .pid } (process group)...")
        try :
            os .killpg (os .getpgid (proc .pid ),signal .SIGINT )
        except Exception :
            pass 


    signal .signal (signal .SIGINT ,_terminate )
    signal .signal (signal .SIGTERM ,_terminate )

    try :
        returncode =proc .wait ()
        print (f"Streamlit exited with code {returncode }")
        return returncode 
    except KeyboardInterrupt :

        _terminate (signal .SIGINT ,None )
        try :
            proc .wait (timeout =10 )
        except subprocess .TimeoutExpired :
            print ("Streamlit did not exit in time; killing process group...")
            try :
                os .killpg (os .getpgid (proc .pid ),signal .SIGKILL )
            except Exception :
                pass 
        return 0 


if __name__ =='__main__':
    sys .exit (main ())
