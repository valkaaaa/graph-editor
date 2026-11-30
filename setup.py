import os, sys

def setup_package():
    ROOT = os.path.dirname(os.path.abspath(__file__))
    PKG = os.path.join(ROOT, 'grapheditor')

    for p in (ROOT, PKG):
        if p not in sys.path:
            sys.path.insert(0, p)
    os.chdir(ROOT)
