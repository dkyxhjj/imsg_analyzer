import sqlite3, pandas as pd
from pathlib import Path

db = Path.home() / "Desktop" / "chat_copy.db"
con = sqlite3.connect(db)

# 1. Apple stores time as ns since 2001-01-01, not unix epoch
# 2. Newer messages put text in attributedBody (blob), not the text column
# 3. handle table maps the ROWID to the actual phone/email
q = """
SELECT
  m.ROWID              as id,
  m.text               as text,
  m.attributedBody     as body_blob,
  datetime(m.date/1000000000 + 978307200, 'unixepoch', 'localtime') as ts,
  m.is_from_me         as from_me,
  h.id                 as contact,
  m.service            as service
FROM message m
LEFT JOIN handle h ON m.handle_id = h.ROWID
ORDER BY m.date;
"""
df = pd.read_sql_query(q, con)
con.close()

# recover text from attributedBody when the text column is empty
def recover(row):
    if pd.notna(row["text"]) and row["text"]:
        return row["text"]
    blob = row["body_blob"]
    if blob is None:
        return None
    try:
        s = blob.decode("utf-8", errors="ignore")
        # attributedBody wraps the string; grab what's after the NSString marker
        marker = "NSString"
        i = s.find(marker)
        if i == -1:
            return None
        chunk = s[i + len(marker):]
        # skip the type bytes, find the first printable run
        start = 0
        while start < len(chunk) and not chunk[start].isprintable():
            start += 1
        return chunk[start:].split("\x86")[0].split("\x02")[0].strip() or None
    except Exception:
        return None

df["message"] = df.apply(recover, axis=1)
df = df.drop(columns=["text", "body_blob"])
df["ts"] = pd.to_datetime(df["ts"])

df.to_csv(Path.home() / "Desktop" / "imessages.csv", index=False)
print(f"{len(df):,} messages, {df['ts'].min()} → {df['ts'].max()}")
print(f"recovered text on {df['message'].notna().mean():.0%} of rows")