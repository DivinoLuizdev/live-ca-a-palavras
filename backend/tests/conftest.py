import os
import sys
from pathlib import Path

os.environ["LWS_DICT_API"] = "off"  # testes não dependem de rede
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
