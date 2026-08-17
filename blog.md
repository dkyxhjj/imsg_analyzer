# I Ran My Own Group Chats Through a Data Pipeline. Here's What Two Years of Texting Taught Me.

I've had the same iPhone number for years, which means my Messages database is basically a fossil record of every era of my life, compressed into one 320MB SQLite file. So I pulled a local copy, wrote a pipeline to decode it properly (more on that below — turns out Apple does *not* make this easy), and pointed it at two group chats that couldn't be more different: **"bigbodybenzzz,"** my hometown Toronto crew, and **"hello kitty 😻,"** my UCLA freshman dorm roommates. Same me, two completely different social operating systems.

Everything here is local analysis — no message content ever left my machine or touched an external API. Just Python, SQLite, and me actually reading a lot of my own texts.

---

## First, the annoying part: getting the data out cleanly

Two schema quirks nearly wrecked the whole thing before I caught them.

**Timestamps** aren't Unix epoch — they're nanoseconds since January 1, 2001, Apple's own reference point. Easy fix once you know it.

**The real problem**: recent messages don't store their text in the obvious `text` column. Instead it's buried in `attributedBody`, a binary blob in a legacy Apple archive format from the NeXT era. My first attempt at parsing it used a lossy regex and produced garbage — messages like *"+Pguys this is the last summer where I think most of us r gonna be back in toronto"* with a stray `+` and `P` glued onto the front. I had to go byte-by-byte to find the actual pattern (a length-prefixed string hiding behind a `\x2b` marker) before the text came out clean. Then, separately, I discovered pandas silently converts SQL `NULL` into `NaN` instead of Python's `None` — which meant my first "recovery rate" check was lying to me by reporting 0 rows needed decoding when actually 1,526 did. Both bugs are the kind that fail silently and just quietly corrupt your data instead of crashing, which is the worst kind.

Once that was sorted: **99.3% and 99.9% text recovery** on the two chats, respectively. Good enough to trust.

---

## Chat 1: bigbodybenzzz — the hometown crew

**10,217 messages, June 16 – August 16.** Five people: me, plus friends I've pseudonymized-then-de-anonymized as **rz**, **bt**, **jin**, and **jess** (with their blessing, sort of — I asked area codes to confirm who was who and they told me directly).

The very first meaningful message in the whole window sets the tone for the entire summer: *"guys this is the last summer where I think most of us r gonna be back in toronto."* Everyone in this chat knew the clock was ticking on this configuration of friends, and it shows — the volume is relentless, peaking hard between 6–9pm every single day.

**What the chat is actually about:** poker, constantly. Not casual poker — hand-history breakdowns with real GTO vocabulary (blockers, MDF, SPR, range checks), live-narrated in real time whether we were playing online via PokerNow or at an actual casino. Layered on top starting mid-July: World Cup sports betting, which produced the single most tense stretch of the whole chat — a multi-hour England–France parlay sweat where I was legitimately more nervous than "the pregnancy scare," in my own words at the time.

**The stats told a story I already suspected but couldn't prove until I ran the numbers:**

- **bt gets named by other people 323 times** — more than anyone else, despite not sending the most messages. He's the group's designated roast target, and the data backs up what I remembered: everyone constantly narrating his "nitty" (overly cautious) poker plays back to him.
- **jin's single most distinctive word, used nowhere else in the chat, is "richsrd"** — his own running misspelling of my name, used 15 times. That's not a typo, that's a bit.
- **bt's exclusive vocabulary is almost entirely poker jargon** — caller, mp, xr, btn, preflop — confirming he's the one actually trying to get better and asking real strategy questions, even while getting clowned on.
- **rz's signature word is "bang"** — his caption of choice every time he posted a sports-betting win screenshot.
- Response times across the board hover around 10–20 *seconds*, not minutes. This isn't a chat where people reply — it's a chat where people are all already there, mid-conversation, all day.

**Reactions (tapbacks) told a smaller but sharp story too:** only 87 across 10,000+ messages — this group replies with words, not taps — but jin sent nearly half of them alone (43), and "Liked" was the dominant flavor. bt, notably, is the only person to ever receive a "Disliked" tapback in the whole chat. Consistent pattern, different signal.

By August, the chat's energy shifts from pure chaos toward planning a recurring home poker game in a half-finished new house, and toward people's actual summer-ending travel plans. The window closes with everyone still tight, still roasting each other, still owing each other money.

---

## Chat 2: hello kitty 😻 — the dorm

**14,078 messages, September 17, 2024 – February 23, 2025.** Despite being tagged as a "group chat," it's actually three people — me and two roommates I've called Person A ("Ryan," in the chat itself) and Person B ("Tyler") — because iOS lets you slap a custom name on any thread regardless of size.

This one has a shape you can see from across the room: **~10,400 of the 14,078 messages — 74% of the whole five-month chat — happened in the first six weeks.** Move-in week alone produced roughly 3,000 messages. Then it falls off a cliff in November and stays quiet through finals and winter break, with a small rebound come January.

That's not the friendship cooling — reading November through February shows the exact same warmth and inside jokes as September. What changed is that **the opening weeks of freshman year are just objectively more narratable.** Move-in chaos, meeting girls on the dorm floor, party-hopping, live-texting from inside social situations you needed an exit strategy from — that's a lot of real-time content. Once midterms hit and life becomes routine, there's simply less to narrate blow-by-blow even while spending just as much time together in person.

The chat's own name is a callback — on November 2nd, someone signs off a chaotic night with *"Gg hello kitties,"* and that's clearly the group's self-given nickname made official.

**A few numbers that surprised me:**

- **Ryan gets talked about by others 178 times — more than Tyler, despite Tyler sending 5,052 messages to Ryan's 3,471.** Being mentioned and being talkative are different metrics, and Ryan's the one people are narrating *about*, largely because of an ongoing relationship subplot.
- That subplot has a real ending: on **February 22, 2025**, Ryan's girlfriend took his phone, read what we'd said about her in this exact chat, and they broke up that same night. It's the one moment the tone shifts from bit to real accountability — both Tyler and I owned our part in it rather than deflecting. The extracted window ends the next day, unresolved.
- Reaction density here is way lower than the Toronto chat — just 20 tapbacks across 14,000 messages — but Tyler alone sent 12 of them, and "Loved" was the most common type by a wide margin, mostly landing on my messages. Makes sense: I was the chat's primary live-narrator, and narrated chaos gets loved, not liked.
- Tyler's exclusive vocabulary includes "github" (tracks — he's a CS major) alongside "motherfucker" used in an oddly biblical, over-the-top register that matches his personality perfectly once you've read enough of his messages.

---

## What comparing them actually taught me

These are the same person (me) in two totally different social configurations, and the data makes the contrast obvious in a way that "vibes" alone wouldn't have proven:

- **Toronto is steady-state; UCLA is a decay curve.** The hometown chat's volume barely varies week to week — it's a stable, long-running system. The dorm chat is a single enormous spike followed by a long tail, because it's capturing the *specific, non-repeatable intensity* of freshman-year move-in.
- **Toronto is analytical; UCLA is narrative.** One chat's signature vocabulary is GTO poker terminology. The other's is slang and live play-by-play of a Tuesday night. Same brain, very different registers depending on who's on the other end.
- **Being talked about and talking a lot are genuinely different things**, and only one group chat rewarded me for figuring that out (bt in Toronto, Ryan at UCLA — both the most-discussed person in their respective chats without being the most prolific texter).
- **The "boring" months are not actually boring** — they just don't generate volume. The dorm chat's real emotional peak (the breakup) happened in month five, in the quietest stretch of the whole dataset. If I'd only looked at the monthly-volume chart, I'd have assumed nothing was happening there. You have to actually read the thing.

Full write-ups, all six core stat charts, reaction breakdowns, and vocabulary/name-drop data for both chats are sitting in `bigbodybenzzz/` and `hello_kitty/` if you want to go deeper than a blog post allows.
