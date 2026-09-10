import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import SHDA


broker_id = int(os.getenv("SHDA_BROKER_ID", "81"))
dni = os.getenv("SHDA_DNI") or input("DNI: ")
user = os.getenv("SHDA_USER") or input("Broker user: ")
password = os.getenv("SHDA_PASSWORD") or getpass.getpass("Broker password: ")

client = SHDA.SHDA(broker_id, dni, user, password)

print("Bluechips:")
print(client.get_bluechips("24hs"))
print("MERVAL:")
print(client.get_MERVAL())
