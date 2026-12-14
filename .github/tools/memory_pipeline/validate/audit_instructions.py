import os
import subprocess
import sys

pipeline = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, pipeline)
from lifecycle import report


if __name__ == '__main__':
    report()
    result = subprocess.run([sys.executable, os.path.join(pipeline, 'validate', 'audit.py'), *sys.argv[1:]])
    sys.exit(result.returncode)