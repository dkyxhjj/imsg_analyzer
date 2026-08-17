import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

CSV = "/Users/chengtaili/Desktop/imsg-analysis/messages.csv"
OUT_DIR = "/Users/chengtaili/Desktop/imsg-analysis"

PEOPLE_ORDER = ["Me", "Person A", "Person B", "Person C", "Person D", "Person E", "Unknown"]

df = pd.read_csv(CSV, parse_dates=["timestamp"])
df = df.sort_values("timestamp").reset_index(drop=True)

people = [p for p in PEOPLE_ORDER if p in df["sender"].unique()]
# Exclude "Unknown" and rare/system-ish senders from per-person stats where noted,
# but keep them for volume charts. Main per-person charts focus on real participants.
real_people = [p for p in people if p != "Unknown"]

# ---------------------------------------------------------------------------
# 1. Message count per person
# ---------------------------------------------------------------------------
counts = df["sender"].value_counts().reindex(real_people).fillna(0)
fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(counts.index, counts.values, color="#4C72B0")
ax.set_title("Message Count per Person")
ax.set_ylabel("Messages")
ax.set_xlabel("Person")
for i, v in enumerate(counts.values):
    ax.text(i, v + 20, str(int(v)), ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/01_message_count_per_person.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 2. Messages by hour of day (heatmap: person x hour)
# ---------------------------------------------------------------------------
df["hour"] = df["timestamp"].dt.hour
heat = df[df["sender"].isin(real_people)].groupby(["sender", "hour"]).size().unstack(fill_value=0)
heat = heat.reindex(index=real_people, columns=range(24), fill_value=0)

fig, ax = plt.subplots(figsize=(12, 5))
im = ax.imshow(heat.values, aspect="auto", cmap="viridis")
ax.set_yticks(range(len(heat.index)))
ax.set_yticklabels(heat.index)
ax.set_xticks(range(24))
ax.set_xticklabels(range(24))
ax.set_xlabel("Hour of Day (local time)")
ax.set_title("Message Activity Heatmap by Hour")
fig.colorbar(im, ax=ax, label="Messages")
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/02_hourly_heatmap.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 3. Median response time per person
#    Response = time between a message and the NEXT message from a DIFFERENT person.
#    We attribute the response time to the person who sent the reply.
# ---------------------------------------------------------------------------
resp_times = {p: [] for p in real_people}
rows = df[["sender", "timestamp"]].to_dict("records")
for i in range(1, len(rows)):
    prev = rows[i - 1]
    cur = rows[i]
    if cur["sender"] != prev["sender"] and cur["sender"] in resp_times:
        delta = (cur["timestamp"] - prev["timestamp"]).total_seconds()
        if 0 <= delta <= 4 * 3600:  # cap at 4h to match the "conversation gap" threshold used later
            resp_times[cur["sender"]].append(delta)

median_resp = {p: (np.median(v) / 60 if v else np.nan) for p, v in resp_times.items()}  # minutes
med_series = pd.Series(median_resp).reindex(real_people)

fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(med_series.index, med_series.values, color="#DD8452")
ax.set_title("Median Response Time per Person\n(reply to previous message, capped at 4h)")
ax.set_ylabel("Minutes")
ax.set_xlabel("Person")
for i, v in enumerate(med_series.values):
    if not np.isnan(v):
        ax.text(i, v + max(med_series.values) * 0.01, f"{v:.1f}m", ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/03_median_response_time.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 4. Who starts conversations most (first message after a 4h+ gap)
# ---------------------------------------------------------------------------
df["gap_seconds"] = df["timestamp"].diff().dt.total_seconds()
df["is_starter"] = (df["gap_seconds"].isna()) | (df["gap_seconds"] >= 4 * 3600)
starters = df[df["is_starter"] & df["sender"].isin(real_people)]["sender"].value_counts().reindex(real_people).fillna(0)

fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(starters.index, starters.values, color="#55A868")
ax.set_title("Conversation Starters\n(first message after a 4h+ gap)")
ax.set_ylabel("Times Started Conversation")
ax.set_xlabel("Person")
for i, v in enumerate(starters.values):
    ax.text(i, v + max(starters.values) * 0.01, str(int(v)), ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/04_conversation_starters.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 5. Message volume by month over the chat's lifetime
# ---------------------------------------------------------------------------
df["month"] = df["timestamp"].dt.to_period("M").astype(str)
monthly = df.groupby("month").size()

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(monthly.index, monthly.values, marker="o", color="#4C72B0")
ax.set_title("Message Volume by Month")
ax.set_ylabel("Messages")
ax.set_xlabel("Month")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/05_monthly_volume.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# 6. Average message length per person (characters, text messages only)
# ---------------------------------------------------------------------------
text_df = df[df["text"].notna() & df["sender"].isin(real_people)].copy()
text_df["length"] = text_df["text"].astype(str).str.len()
avg_len = text_df.groupby("sender")["length"].mean().reindex(real_people)

fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(avg_len.index, avg_len.values, color="#C44E52")
ax.set_title("Average Message Length per Person")
ax.set_ylabel("Characters")
ax.set_xlabel("Person")
for i, v in enumerate(avg_len.values):
    if not np.isnan(v):
        ax.text(i, v + 0.5, f"{v:.1f}", ha="center", fontsize=9)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/06_avg_message_length.png", dpi=150)
plt.close(fig)

# ---------------------------------------------------------------------------
# Print summary stats to console for the checkpoint
# ---------------------------------------------------------------------------
print("=== Message count per person ===")
print(counts)
print()
print("=== Median response time (minutes) ===")
print(med_series)
print()
print("=== Conversation starters (4h+ gap) ===")
print(starters)
print()
print("=== Monthly volume ===")
print(monthly)
print()
print("=== Avg message length (chars) ===")
print(avg_len)
print()
print("Charts saved to", OUT_DIR)
