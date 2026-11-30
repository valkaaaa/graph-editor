def main():
    import tkinter as tk
    from tkinterdnd2 import TkinterDnD
    from grapheditor.main import AdvancedGraphEditorApp
    from setup import setup_package

    setup_package()
    root = TkinterDnD.Tk()
    app = AdvancedGraphEditorApp(root)
    root.mainloop()

if __name__ == '__main__': main()
