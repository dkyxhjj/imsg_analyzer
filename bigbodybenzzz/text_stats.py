"""
Vocabulary + name-drop analysis. Usage:
    python3 text_stats.py <messages_csv> <out_dir> <people_csv> <name_tokens_json>

people_csv: comma-separated list of person labels in display order, e.g. "Me,rz,bt,jin,jess"
name_tokens_json: JSON dict mapping person -> list of name tokens to search for, e.g.
    '{"Me": ["richard","rich"], "rz": ["ryan"]}'
"""
import sys
import json
import re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from collections import Counter, defaultdict

MESSAGES_CSV, OUT_DIR, PEOPLE_CSV, NAME_TOKENS_JSON = sys.argv[1:5]
PEOPLE = PEOPLE_CSV.split(",")
NAME_TOKENS = json.loads(NAME_TOKENS_JSON)

df = pd.read_csv(MESSAGES_CSV)
df = df[df["text"].notna()]

WORD_RE = re.compile(r"[a-zA-Z']+")


def tokenize(text):
    return [w.lower() for w in WORD_RE.findall(text) if len(w) > 1 or w.lower() in ("i", "u")]


# ---------------------------------------------------------------------------
# Vocabulary stats
# ---------------------------------------------------------------------------
per_person_words = {}
per_person_total = {}
for p in PEOPLE:
    texts = df[df["sender"] == p]["text"].astype(str).tolist()
    words = []
    for t in texts:
        words.extend(tokenize(t))
    per_person_words[p] = Counter(words)
    per_person_total[p] = len(words)

vocab_rows = []
for p in PEOPLE:
    vocab = len(per_person_words[p])
    total = per_person_total[p]
    ttr = vocab / total if total else 0
    vocab_rows.append({"person": p, "distinct_words": vocab, "total_words": total, "type_token_ratio": round(ttr, 4)})
vocab_df = pd.DataFrame(vocab_rows)
vocab_df.to_csv(f"{OUT_DIR}/word_stats.csv", index=False)

# Exclusive/signature words (used by exactly one person, >=3 times)
all_users_of_word = {}
for p in PEOPLE:
    for w in per_person_words[p]:
        all_users_of_word.setdefault(w, set()).add(p)

sig_rows = []
for p in PEOPLE:
    exclusive = [(w, c) for w, c in per_person_words[p].items() if len(all_users_of_word[w]) == 1 and c >= 3]
    exclusive.sort(key=lambda x: -x[1])
    for w, c in exclusive[:20]:
        sig_rows.append({"person": p, "word": w, "count": c})
pd.DataFrame(sig_rows).to_csv(f"{OUT_DIR}/signature_words.csv", index=False)

# Chart: vocabulary size + type-token ratio
fig, axes = plt.subplots(1, 2, figsize=(13, 5))
axes[0].bar(vocab_df["person"], vocab_df["distinct_words"], color="#4C72B0")
axes[0].set_title("Distinct Words Used per Person")
axes[0].set_ylabel("Distinct words")
for i, v in enumerate(vocab_df["distinct_words"]):
    axes[0].text(i, v + max(vocab_df["distinct_words"]) * 0.01, str(v), ha="center", fontsize=9)

axes[1].bar(vocab_df["person"], vocab_df["type_token_ratio"], color="#55A868")
axes[1].set_title("Vocabulary Richness (distinct / total words)")
axes[1].set_ylabel("Type-token ratio")
for i, v in enumerate(vocab_df["type_token_ratio"]):
    axes[1].text(i, v + 0.005, f"{v:.3f}", ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/word_stats_vocabulary.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# Name-drop stats
# ---------------------------------------------------------------------------
patterns = {p: re.compile(r"\b(" + "|".join(re.escape(t) for t in toks) + r")\b", re.IGNORECASE)
            for p, toks in NAME_TOKENS.items()}

total_mentions = defaultdict(int)
mentions_by_others = defaultdict(int)
mentions_by_self = defaultdict(int)

for _, row in df.iterrows():
    text = str(row["text"])
    sender = row["sender"]
    for target, pat in patterns.items():
        n = len(pat.findall(text))
        if n:
            total_mentions[target] += n
            if sender == target:
                mentions_by_self[target] += n
            else:
                mentions_by_others[target] += n

name_rows = []
for p in PEOPLE:
    name_rows.append({
        "person": p,
        "total_mentions": total_mentions[p],
        "mentions_by_others": mentions_by_others[p],
        "mentions_by_self": mentions_by_self[p],
    })
name_df = pd.DataFrame(name_rows)
name_df.to_csv(f"{OUT_DIR}/name_drops.csv", index=False)

fig, ax = plt.subplots(figsize=(9, 5))
x = np.arange(len(PEOPLE))
width = 0.35
ax.bar(x - width / 2, name_df["mentions_by_others"], width, label="By others", color="#DD8452")
ax.bar(x + width / 2, name_df["mentions_by_self"], width, label="By self", color="#8172B2")
ax.set_xticks(x)
ax.set_xticklabels(PEOPLE)
ax.set_title("Name Drops per Person")
ax.set_ylabel("Mentions")
ax.legend()
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/name_drops.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# Console output
# ---------------------------------------------------------------------------
print("=== Vocabulary stats ===")
print(vocab_df.to_string(index=False))
print()
print("=== Signature words (top 10 per person) ===")
for p in PEOPLE:
    words = [f"{r['word']}({r['count']})" for r in sig_rows if r["person"] == p][:10]
    print(f"{p}: " + ", ".join(words))
print()
print("=== Name drops ===")
print(name_df.to_string(index=False))
print()
print("Saved to", OUT_DIR)
