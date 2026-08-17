import sqlite3
import struct
import pandas as pd

DB_PATH = "/Users/chengtaili/Desktop/chat_copy.db"
CHAT_ID = 741
OUT_CSV = "/Users/chengtaili/Desktop/imsg-analysis/hello_kitty/messages.csv"

NSSTRING_MARKERS = (b"NSMutableString", b"NSString")


def extract_text_from_attributed_body(blob: bytes) -> str | None:
    """Parse the legacy NeXT 'streamtyped' archive iMessage uses for attributedBody.

    Layout around the message text is consistently:
      NSString | NSMutableString  ->  4 header bytes (\\x01\\x94/\\x95\\x84\\x01)
      -> \\x2b type marker -> length byte(s) -> UTF-8 text
    Length is a single byte if < 0x80, else \\x81 followed by a little-endian
    uint16. This mirrors the parsing approach used by imessage-exporter.
    """
    if blob is None:
        return None

    idx = -1
    marker_len = 0
    for marker in NSSTRING_MARKERS:
        pos = blob.find(marker)
        if pos != -1:
            idx = pos
            marker_len = len(marker)
            break
    if idx == -1:
        return None

    pos = idx + marker_len + 4  # skip class-version bytes (\x01\x94\x84\x01)
    if pos >= len(blob) or blob[pos] != 0x2B:
        return None
    pos += 1  # skip the '+' type marker

    if pos >= len(blob):
        return None
    length_byte = blob[pos]
    if length_byte == 0x81:
        if pos + 3 > len(blob):
            return None
        strlen = struct.unpack("<H", blob[pos + 1:pos + 3])[0]
        text_start = pos + 3
    else:
        strlen = length_byte
        text_start = pos + 1

    text = blob[text_start:text_start + strlen]
    try:
        decoded = text.decode("utf-8")
    except UnicodeDecodeError:
        decoded = text.decode("utf-8", errors="ignore")
    decoded = decoded.strip()
    return decoded if decoded else None


def main():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    query = """
    SELECT
        m.ROWID AS id,
        datetime(m.date/1000000000 + 978307200, 'unixepoch', 'localtime') AS timestamp,
        m.is_from_me,
        h.id AS handle_identifier,
        m.text,
        m.attributedBody
    FROM message m
    JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
    LEFT JOIN handle h ON h.ROWID = m.handle_id
    WHERE cmj.chat_id = ?
    ORDER BY m.date ASC
    """
    df = pd.read_sql_query(query, conn, params=(CHAT_ID,))
    conn.close()

    total = len(df)

    def resolve_sender(row):
        if row["is_from_me"] == 1:
            return "me"
        return row["handle_identifier"] if pd.notna(row["handle_identifier"]) else "unknown"

    df["sender"] = df.apply(resolve_sender, axis=1)

    recovered_from_blob = 0
    blob_attempts = 0

    def resolve_text(row):
        nonlocal recovered_from_blob, blob_attempts
        if pd.notna(row["text"]) and str(row["text"]).strip() != "":
            return row["text"]
        blob = row["attributedBody"]
        if isinstance(blob, (bytes, bytearray)):
            blob_attempts += 1
            recovered = extract_text_from_attributed_body(bytes(blob))
            if recovered:
                recovered_from_blob += 1
                return recovered
        return None

    df["recovered_text"] = df.apply(resolve_text, axis=1)

    out = df[["id", "timestamp", "sender", "recovered_text"]].rename(
        columns={"recovered_text": "text"}
    )
    out.to_csv(OUT_CSV, index=False)

    has_text = out["text"].notna().sum()
    null_text = total - has_text

    orig_has_text = (df["text"].notna() & (df["text"].astype(str).str.strip() != "")).sum()

    print(f"Total rows: {total}")
    print(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"Rows with text via `text` column: {orig_has_text}")
    print(f"Rows needing attributedBody decode: {blob_attempts}")
    print(f"Rows recovered from attributedBody: {recovered_from_blob}")
    print(f"Total rows with non-null text (final): {has_text} ({has_text/total:.1%})")
    print(f"Rows with NO recoverable text (final): {null_text} ({null_text/total:.1%})")
    print(f"Unique senders: {out['sender'].unique().tolist()}")
    print(f"Saved to {OUT_CSV}")


if __name__ == "__main__":
    main()
