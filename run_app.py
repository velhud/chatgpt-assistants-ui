import sys
import traceback
import webbrowser
import threading
import time
from tkinter import Tk, messagebox
import signal
import os

def open_browser():
    # Wait a bit to ensure server is up
    time.sleep(1.5)
    webbrowser.open('http://127.0.0.1:5000')

def create_tray_icon():
    root = Tk()
    root.withdraw()  # Hide the main window
    
    def on_closing():
        if messagebox.askokcancel("Quit", "Do you want to close the application?"):
            # Send SIGTERM signal to ourselves
            if sys.platform == 'win32':
                import win32api
                win32api.GenerateConsoleCtrlEvent(0, 0)
            else:
                os.kill(os.getpid(), signal.SIGTERM)
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    return root

def main():
    try:
        # Start browser opener in a thread
        threading.Thread(target=open_browser, daemon=True).start()
        
        # Create tray icon for clean exit
        root = create_tray_icon()
        
        # Import and run Flask app
        from app import app, init_app_data
        init_app_data()
        
        # Run Flask with the ability to handle signals
        app.run(debug=False, host='127.0.0.1', port=5000, use_reloader=False)
        
    except Exception as e:
        print("An error occurred:")
        print(str(e))
        print("\nFull traceback:")
        traceback.print_exc()
        input("\nPress Enter to exit...")
        sys.exit(1)

if __name__ == "__main__":
    main()
