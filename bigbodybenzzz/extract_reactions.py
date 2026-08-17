"""
Generic tapback/reaction extractor. Copy into a chat's subfolder and edit
DB_PATH / CHAT_ID / NAME_MAP_CSV / OUT_CSV, or import and call main() directly.

iMessage stores a tapback as its own row in `message` with
associated_message_type in [2000..2007] and associated_message_guid pointing
at the guid of the message it reacts to (format "p:<part>/<GUID>" or just
"<GUID>"). Rows with associated_message_type in [3000..3007] are *removals*
of a previously-placed reaction and are excluded from counts here.
"""
import sqlite3
import struct
import re
import csv
import pandas as pd

REACTION_LABELS = {
    2000: "Loved",
    2001: "Liked",
    2002: "Disliked",
    2003: "Laughed",
    2004: "Emphasized",
    2005: "Questioned",
    2006: "Emoji",
    2007: "Emoji",
}

NSSTRING_MARKERS = (b"NSMutableString", b"NSString")


def extract_text_from_attributed_body(blob: bytes) -> str | None:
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
    pos = idx + marker_len + 4
    if pos >= len(blob) or blob[pos] != 0x2B:
        return None
    pos += 1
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


def strip_guid(raw):
    if raw is None:
        return None
    if "/" in raw:
        return raw.split("/")[-1]
    if raw.startswith("bp:"):
        return raw[3:]
    return raw


def extract_emoji(text):
    if not isinstance(text, str):
        return None
    m = re.match(r"Reacted (.+?) to ", text)
    return m.group(1) if m else None


def load_name_map(name_map_csv):
    with open(name_map_csv) as f:
        rows = list(csv.DictReader(f))
    handle_to_name = {}
    for r in rows:
        handle = r["handle"]
        pseudonym = r.get("pseudonym", "")
        real_name = (r.get("real_name") or "").strip()
        handle_to_name[handle] = real_name if real_name else pseudonym
    return handle_to_name


def main(db_path, chat_id, name_map_csv, out_csv):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)

    reaction_query = """
    SELECT
        m.ROWID AS id,
        datetime(m.date/1000000000 + 978307200, 'unixepoch', 'localtime') AS timestamp,
        m.is_from_me,
        h.id AS handle_identifier,
        m.associated_message_type,
        m.associated_message_guid,
        m.text AS reaction_text
    FROM message m
    JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
    LEFT JOIN handle h ON h.ROWID = m.handle_id
    WHERE cmj.chat_id = ?
      AND m.associated_message_type BETWEEN 2000 AND 2007
    ORDER BY m.date ASC
    """
    react_df = pd.read_sql_query(reaction_query, conn, params=(chat_id,))

    target_query = """
    SELECT m.guid, m.is_from_me, h.id AS handle_identifier, m.text, m.attributedBody
    FROM message m
    JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
    LEFT JOIN handle h ON h.ROWID = m.handle_id
    WHERE cmj.chat_id = ?
    """
    target_df = pd.read_sql_query(target_query, conn, params=(chat_id,))
    conn.close()

    name_map = load_name_map(name_map_csv)

    def resolve_name(is_from_me, handle_identifier):
        if is_from_me == 1:
            return name_map.get("me", "Me")
        if pd.isna(handle_identifier):
            return name_map.get("unknown", "Unknown")
        return name_map.get(handle_identifier, handle_identifier)

    # Build guid -> (sender, text) lookup for targets
    target_lookup = {}
    for _, row in target_df.iterrows():
        text = row["text"]
        if pd.isna(text) or str(text).strip() == "":
            blob = row["attributedBody"]
            text = extract_text_from_attributed_body(bytes(blob)) if isinstance(blob, (bytes, bytearray)) else None
        sender = resolve_name(row["is_from_me"], row["handle_identifier"])
        target_lookup[row["guid"]] = (sender, text)

    out_rows = []
    unmatched = 0
    for _, row in react_df.iterrows():
        reactor = resolve_name(row["is_from_me"], row["handle_identifier"])
        rtype = int(row["associated_message_type"])
        label = REACTION_LABELS.get(rtype, "Unknown")
        emoji = extract_emoji(row["reaction_text"]) if rtype in (2006, 2007) else None
        target_guid = strip_guid(row["associated_message_guid"])
        target_sender, target_text = target_lookup.get(target_guid, (None, None))
        if target_sender is None:
            unmatched += 1
        out_rows.append({
            "id": row["id"],
            "timestamp": row["timestamp"],
            "reactor": reactor,
            "reaction_type": label,
            "emoji": emoji,
            "target_sender": target_sender,
            "target_text": target_text,
        })

    out_df = pd.DataFrame(out_rows)
    out_df.to_csv(out_csv, index=False)

    print(f"Total reactions extracted: {len(out_df)}")
    print(f"Unmatched targets (original message not found, e.g. deleted/edited): {unmatched}")
    print()
    print("Reaction type breakdown:")
    print(out_df["reaction_type"].value_counts())
    print()
    print("Reactions given per person:")
    print(out_df["reactor"].value_counts())
    print()
    print("Reactions received per person:")
    print(out_df["target_sender"].value_counts())
    print()
    print(f"Saved to {out_csv}")


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:5])
