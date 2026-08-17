"""
Generic reaction-chart generator. Usage:
    python3 analyze_reactions.py <reactions_csv> <out_dir> <person1,person2,...>
"""
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REACTION_CSV, OUT_DIR, PEOPLE_CSV = sys.argv[1:4]
PEOPLE_ORDER = PEOPLE_CSV.split(",")

df = pd.read_csv(REACTION_CSV)

# ---------------------------------------------------------------------------
# 1. Overall reaction type distribution
# ---------------------------------------------------------------------------
type_counts = df["reaction_type"].value_counts()
fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(type_counts.index, type_counts.values, color="#4C72B0")
ax.set_title("Reaction Type Distribution")
ax.set_ylabel("Count")
ax.set_xlabel("Reaction Type")
for i, v in enumerate(type_counts.values):
    ax.text(i, v + 0.2, str(int(v)), ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/reactions_01_type_distribution.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 2. Reactions given vs received per person (grouped bar)
# ---------------------------------------------------------------------------
given = df["reactor"].value_counts().reindex(PEOPLE_ORDER).fillna(0)
received = df["target_sender"].value_counts().reindex(PEOPLE_ORDER).fillna(0)

import numpy as np
x = np.arange(len(PEOPLE_ORDER))
width = 0.35
fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(x - width / 2, given.values, width, label="Given", color="#55A868")
ax.bar(x + width / 2, received.values, width, label="Received", color="#DD8452")
ax.set_xticks(x)
ax.set_xticklabels(PEOPLE_ORDER)
ax.set_title("Reactions Given vs Received per Person")
ax.set_ylabel("Count")
ax.legend()
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/reactions_02_given_vs_received.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 3. Reaction type breakdown per person received (stacked bar)
# ---------------------------------------------------------------------------
pivot = df.groupby(["target_sender", "reaction_type"]).size().unstack(fill_value=0)
pivot = pivot.reindex(PEOPLE_ORDER).fillna(0)

fig, ax = plt.subplots(figsize=(10, 6))
bottom = np.zeros(len(pivot))
colors = plt.cm.tab10.colors
for i, col in enumerate(pivot.columns):
    ax.bar(pivot.index, pivot[col].values, bottom=bottom, label=col, color=colors[i % len(colors)])
    bottom += pivot[col].values
ax.set_title("Reaction Types Received per Person")
ax.set_ylabel("Count")
ax.legend(title="Reaction Type", bbox_to_anchor=(1.02, 1), loc="upper left")
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/reactions_03_type_breakdown_per_person.png", dpi=150)
plt.close(fig)

print("=== Reaction type distribution ===")
print(type_counts)
print()
print("=== Given per person ===")
print(given)
print()
print("=== Received per person ===")
print(received)
print()
print("=== Type breakdown received per person ===")
print(pivot)
print()
print("Charts saved to", OUT_DIR)
