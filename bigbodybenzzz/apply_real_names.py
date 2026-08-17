import csv
import pandas as pd

NAME_MAP_CSV = "/Users/chengtaili/Desktop/imsg-analysis/bigbodybenzzz/name_map.csv"

with open(NAME_MAP_CSV) as f:
    reader = csv.DictReader(f)
    rows = [r for r in reader if r.get("handle")]

rename_map = {}
for r in rows:
    pseudonym = r["pseudonym"]
    real_name = (r.get("real_name") or "").strip()
    rename_map[pseudonym] = real_name if real_name else pseudonym

print("Rename map:", rename_map)

for path in [
    "/Users/chengtaili/Desktop/imsg-analysis/bigbodybenzzz/messages.csv",
    "/Users/chengtaili/Richards_Projects/imsg_scraper/bigbodybenzzz/messages.csv",
]:
    df = pd.read_csv(path)
    df["sender"] = df["sender"].replace(rename_map)
    df.to_csv(path, index=False)
    print("Updated", path)
    print(df["sender"].value_counts())
