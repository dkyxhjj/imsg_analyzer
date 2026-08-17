import pandas as pd

IN_CSV = "/Users/chengtaili/Desktop/imsg-analysis/hello_kitty/messages.csv"
OUT_CSV = "/Users/chengtaili/Desktop/imsg-analysis/hello_kitty/messages.csv"
NAME_MAP_CSV = "/Users/chengtaili/Desktop/imsg-analysis/hello_kitty/name_map.csv"

df = pd.read_csv(IN_CSV)

# Stable ordering: first appearance in the chat, "me" first, "unknown" last.
handles_in_order = []
for h in df["sender"]:
    if h not in handles_in_order:
        handles_in_order.append(h)

other_handles = [h for h in handles_in_order if h not in ("me", "unknown")]

pseudonym_map = {"me": "Me"}
for i, h in enumerate(other_handles):
    pseudonym_map[h] = f"Person {chr(ord('A') + i)}"
if "unknown" in handles_in_order:
    pseudonym_map["unknown"] = "Unknown"

name_map_df = pd.DataFrame(
    [{"handle": h, "pseudonym": p} for h, p in pseudonym_map.items()]
)
name_map_df.to_csv(NAME_MAP_CSV, index=False)

df["sender"] = df["sender"].map(pseudonym_map)
df.to_csv(OUT_CSV, index=False)

print("Name map:")
print(name_map_df.to_string(index=False))
print()
print("Sender counts after pseudonymization:")
print(df["sender"].value_counts())
