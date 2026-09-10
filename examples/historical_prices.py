import getpass
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import SHDA


broker_id = int(os.getenv("SHDA_BROKER_ID") or input("Broker ID: ").strip())
dni = os.getenv("SHDA_DNI") or input("DNI: ")
user = os.getenv("SHDA_USER") or input("Broker user: ")
password = os.getenv("SHDA_PASSWORD") or getpass.getpass("Broker password: ")

client = SHDA.SHDA(broker_id, dni, user, password)
symbol = input("Symbol: ")
from_date = date(2025, 1, 1)
to_date = date(2025, 1, 31)

print(client.get_daily_history(symbol, from_date, to_date))
