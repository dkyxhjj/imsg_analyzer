# iMessage Group Chat Analysis — How This Works

This documents the pipeline used to analyze local iMessage group chats: safe DB access, text extraction (including the tricky `attributedBody` blob case), pseudonymization, quantitative stats/charts, tapback reactions, and vocabulary/name-drop analysis. Everything runs locally — no message content is ever sent to an external API.

Two chats have been analyzed so far, each in its own subfolder here and mirrored into the project repo:

```
~/Desktop/imsg-analysis/
├── chat_copy.db              # safe working copy of the real Messages DB (see Step 1)
├── venv/                     # shared Python environment (pandas, matplotlib)
├── bigbodybenzzz/            # chat_id 23
└── hello_kitty/               # chat_id 741
```

Each chat folder is self-contained: `messages.csv`, `name_map.csv`, `summary.md`, charts, and the exact scripts used to generate them.

---

## Safety rules (don't skip these)

- **Never touch the live database.** Always work from a copy.
- **Do all work in one scratch folder** (`~/Desktop/imsg-analysis/` here), never scattered across the filesystem.
- **Never send message content to an external API.** Everything here is local Python (sqlite3, pandas, matplotlib) plus manual reading for the qualitative summary.

---

## Prerequisites

```bash
mkdir -p ~/Desktop/imsg-analysis
python3 -m venv ~/Desktop/imsg-analysis/venv
source ~/Desktop/imsg-analysis/venv/bin/activate
pip install pandas matplotlib
```

You also need **Full Disk Access** granted to your terminal/Claude Code app (System Settings → Privacy & Security → Full Disk Access), or Step 1 will fail with "operation not permitted."

---

## Step 1 — Copy the database

```bash
cp ~/Library/Messages/chat.db ~/Desktop/chat_copy.db
# also grab the WAL/SHM sidecars if present, then checkpoint them into the main file
cp ~/Library/Messages/chat.db-wal ~/Desktop/chat_copy.db-wal 2>/dev/null
cp ~/Library/Messages/chat.db-shm ~/Desktop/chat_copy.db-shm 2>/dev/null
sqlite3 ~/Desktop/chat_copy.db "PRAGMA wal_checkpoint(TRUNCATE);"
sqlite3 ~/Desktop/chat_copy.db "SELECT COUNT(*) FROM message;"   # sanity check
```

The WAL checkpoint matters — recent messages can sit in `chat.db-wal` until checkpointed, so skipping this silently drops your newest messages.

## Step 2 — Find the chat you want

```bash
sqlite3 -header -column ~/Desktop/chat_copy.db "
SELECT
  c.ROWID AS chat_id,
  c.display_name,
  COUNT(DISTINCT cmj.message_id) AS msg_count,
  (SELECT COUNT(*) FROM chat_handle_join chj WHERE chj.chat_id = c.ROWID) AS member_count
FROM chat c
JOIN chat_message_join cmj ON cmj.chat_id = c.ROWID
GROUP BY c.ROWID
HAVING member_count > 2 OR (c.display_name IS NOT NULL AND c.display_name != '')
ORDER BY msg_count DESC;
"
```

Note: `chat_handle_join` only counts *other* participants (not you), and a chat can have a custom `display_name` even if it's technically a 1:1 or 3-way thread (this happened with "hello kitty 😻" — a "group chat" that was actually 3 people). Always sanity-check `member_count` against what you find once you extract.

## Step 3 — Extract messages (`extract.py`)

The two trickiest schema facts, both handled in `extract.py`:

1. **Timestamps** are nanoseconds since 2001-01-01, not Unix epoch:
   ```sql
   datetime(m.date/1000000000 + 978307200, 'unixepoch', 'localtime')
   ```
2. **Recent messages store text in `attributedBody`** (a legacy NeXT "streamtyped" binary archive), not the `text` column, when `text` is NULL. The reliable byte layout (reverse-engineered by inspecting raw bytes, not guessed):
   ```
   NSString | NSMutableString  →  4 header bytes (\x01\x94\x84\x01 or \x01\x95\x84\x01)
   → \x2b type marker → length byte(s) → UTF-8 text
   ```
   Length is a single byte if the string is under 128 bytes; otherwise it's `\x81` followed by a little-endian `uint16`. A naive regex-based approach leaks that leading length/marker byte into the text as garbage characters (`+`, `%`, etc.) — don't do that, parse the actual byte offsets like `extract.py` does.

   **Pandas gotcha:** `pd.read_sql_query` turns SQL `NULL` into `float('nan')`, not Python `None`. Checking `x is not None` on a pandas cell silently passes through nulls — use `pd.isna()` / `pd.notna()` instead, or your text-recovery fallback logic will never trigger.

To run on a new chat, copy `extract.py` into a new folder and edit the three constants at the top: `DB_PATH`, `CHAT_ID`, `OUT_CSV`. Then:

```bash
python3 extract.py
```

It prints row count, date range, and the text-recovery rate (should be ~99%+; anything under a couple percent unrecovered is normal — those are attachment-only messages, reactions, or system events with no text by design).

## Step 4 — Pseudonymize (`pseudonymize.py`)

Replaces phone/email handles with stable `Person A`, `Person B`, ... labels (first-appearance order, `Me` and `Unknown` handled specially) and writes `name_map.csv` (handle ↔ pseudonym ↔ optional `real_name` column you can fill in later). Edit the three path constants at the top, then:

```bash
python3 pseudonymize.py
```

**To later apply real names** (once you know them — never guess), add them to the `real_name` column in `name_map.csv` and run `apply_real_names.py` (edit its paths first), which replaces every pseudonym with the real name across all synced copies of `messages.csv`. Rerun `analyze.py` / `analyze_reactions.py` / `text_stats.py` afterward so the charts pick up the new names too.

## Step 5 — Stats & charts (`analyze.py`)

Six charts from `messages.csv`: message count per person, hourly activity heatmap, median response time (reply to the previous message, capped at 4h), conversation starters (first message after a 4h+ gap), monthly volume, average message length. Edit `PEOPLE_ORDER` at the top to match your pseudonyms, then:

```bash
python3 analyze.py
```

## Step 6 — Reactions (`extract_reactions.py` + `analyze_reactions.py`)

Tapbacks (Loved/Liked/Disliked/Laughed/Emphasized/Questioned/custom emoji) are stored as **their own rows** in `message`, not as a property of the message they react to:

- `associated_message_type` 2000–2007 = an active reaction; 3000–3007 = a *removed* reaction (excluded from counts here — small numbers, usually safe to ignore).
- `associated_message_guid` points at the reacted-to message's `guid`, formatted as `p:<part>/<GUID>` — strip everything before and including the `/`.
- The reaction row's own `text` column conveniently already contains a human-readable summary (`Loved "..."`, `Reacted 😢 to "..."`), which is where the custom-emoji character gets extracted from for type 2006/2007.

```bash
python3 extract_reactions.py <chat_copy.db path> <chat_id> <name_map.csv path> <reactions.csv output path>
python3 analyze_reactions.py <reactions.csv path> <output dir> "Me,PersonA,PersonB,..."
```

Produces `reactions.csv` plus 3 charts: type distribution, given-vs-received per person, and reaction-type breakdown per recipient.

## Step 7 — Vocabulary & name-drops (`text_stats.py`)

```bash
python3 text_stats.py <messages.csv path> <output dir> "Me,PersonA,..." '{"Me":["richard","rich"],"PersonA":["ryan"]}'
```

Two things worth knowing about the methodology:

- **Signature words** = words used by exactly one person, at least 3 times, across the whole chat. This is far more revealing than raw vocabulary size — it surfaces real behavioral signal (one person's poker jargon, another's misspelling of your name repeated 15 times, a caption they always use for screenshots) rather than just "who typed the most."
- **Name-drop counts** are split into `mentions_by_others` vs `mentions_by_self`, because "how often do other people talk about you" is a different and more interesting number than raw name frequency. Whole-word regex matching is used to avoid partial-word false positives (e.g. matching "bt" inside a longer word) — spot-check a sample of matches for any 2–3 letter name tokens before trusting the count, since short tokens are the most collision-prone.

Type-token ratio (distinct ÷ total words) is included but is **not a reliable "vocabulary richness" signal on its own** — it's heavily biased by how much someone talked overall (low-volume people trivially score higher). Read it alongside message/word counts, not in isolation.

## Step 8 — Qualitative summary (manual, no shortcuts)

There's no script for this — it means actually reading the chat chronologically (dump `messages.csv` to a plain `sender: text` transcript and read it in chunks), not just eyeballing the stats. The goal is to identify: the chat's overall arc, recurring topics/running bits, and each person's role — grounded in specific things people actually said, not vibes inferred from message counts. Write findings to `summary.md`.

---

## Adding a new chat to this pipeline

1. Repeat Step 2 to get the `chat_id`.
2. `mkdir <new_folder_name>` here and in the project repo.
3. Copy `extract.py`, `pseudonymize.py`, `analyze.py`, `extract_reactions.py`, `analyze_reactions.py`, `text_stats.py` into the new folder; edit the hardcoded constants at the top of `extract.py`/`pseudonymize.py`/`analyze.py` (the reaction/text-stats scripts take arguments instead, no editing needed).
4. Run Steps 3–7 in order.
5. Read the transcript and write `summary.md`.
6. Copy everything (except any raw DB copies) into the mirrored project-repo folder.

## File reference

| File | What it is |
|---|---|
| `messages.csv` | id, timestamp, sender (pseudonym), text — one row per message |
| `name_map.csv` | handle ↔ pseudonym ↔ real_name (editable) |
| `reactions.csv` | id, timestamp, reactor, reaction_type, emoji, target_sender, target_text |
| `word_stats.csv` | distinct_words, total_words, type_token_ratio per person |
| `signature_words.csv` | words used by exactly one person (≥3 times), with counts |
| `name_drops.csv` | total/by-others/by-self mention counts per person |
| `summary.md` | qualitative read: arc, topics, roles, running bits |
| `01`–`06_*.png` | the 6 core stats charts |
| `reactions_0*.png` | the 3 reaction charts |
| `word_stats_vocabulary.png`, `name_drops.png` | vocabulary and name-drop charts |
