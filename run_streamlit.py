import subprocess
from dotenv import load_dotenv

load_dotenv()
import sys
from pathlib import Path

app = Path(__file__).parent / "app" / "streamlit_app.py"
subprocess.run([sys.executable, "-m", "streamlit", "run", str(app)], check=True)

