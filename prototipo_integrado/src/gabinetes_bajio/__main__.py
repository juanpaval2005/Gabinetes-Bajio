"""``python -m gabinetes_bajio``: demostración del caso PED-0101."""
import sys

from .demo import ejecutar_demo

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ejecutar_demo()
