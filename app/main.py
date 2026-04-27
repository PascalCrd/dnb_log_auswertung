import sys
import traceback
from app.interfaces.cli import run_cli

if __name__ == "__main__":
    try:
        run_cli()
    except Exception as e:
        print("\n" + "!" * 60)
        print("KRITISCHER FEHLER BEIM START")
        print("!" * 60)
        traceback.print_exc()
        print("!" * 60)
        input("\nDruecke Enter zum Beenden...")
        sys.exit(1)