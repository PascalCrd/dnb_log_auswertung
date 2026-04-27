import os
import shutil
import subprocess
import sys

def build():
    print("Starte Build-Prozess (ONEFILE)...")
    
    # 1. Alte Build-Artefakte loeschen
    for folder in ["dist", "build"]:
        if os.path.exists(folder):
            print(f"Loesche {folder}-Ordner...")
            shutil.rmtree(folder)
            
    # 2. PyInstaller ausfuehren (Onefile)
    print("Fuehre PyInstaller aus...")
    try:
        subprocess.check_call([sys.executable, "-m", "PyInstaller", "--noconfirm", "dnb_log_auswertung.spec"])
    except subprocess.CalledProcessError as e:
        print(f"Fehler beim Ausfuehren von PyInstaller: {e}")
        sys.exit(1)
        
    # 3. Pruefen ob erfolgreich
    exe_path = os.path.join("dist", "dnb_log_auswertung.exe")
    if not os.path.exists(exe_path):
        print("Build-Fehler: EXE wurde nicht erstellt.")
        sys.exit(1)
        
    # 4. Erfolgsmeldung
    size_mb = os.path.getsize(exe_path) / (1024 * 1024)
    print("\n" + "="*50)
    print("BUILD ERFOLGREICH (ONEFILE)")
    print("="*50)
    print(f"Datei: {exe_path}")
    print(f"Groesse: {size_mb:.2f} MB")
    print("="*50)

if __name__ == "__main__":
    build()
