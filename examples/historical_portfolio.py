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
comitente = input("Comitente: ")
date = input("Date (YYYY-MM-DD): ")

print("ARS:")
print(client.get_portfolio.by_date(comitente, date, "ARS"))
print("USD:")
print(client.get_portfolio.by_date(comitente, date, "USD"))
