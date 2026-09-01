# Editorial review log — Article 50(4) carve-out evidence

**Status:** internal guidance, plus the client-facing template in
[§5](#5-client-template). **Not legal advice.**

**This is the methodology.** Cynify's *own* editorial review log — the record of
review for content published on cynify.io — is a separate artefact and lives in
the site repo at `cynify-trust-guardian:compliance/editorial-review-log.md`; it
is assessed against the bar set out here like any client's.

---

## 1. What this log is for

Article 50(4) of Regulation (EU) 2024/1689 disapplies the AI-generation
disclosure duty where the text

> "has undergone a process of human review or editorial control and where a
> natural or legal person holds editorial responsibility for the publication of
> the content."

A client who labels their AI-generated public-interest text does **not** need
this log. It exists for one purpose only: to evidence the carve-out where a
client relies on it *instead of* labelling.

An unevidenced carve-out is not a carve-out. It is undisclosed AI-generated
text with a claim attached, and that is what control `trn_03` fails a client
for.

## 2. The two-question test

Evidence for the carve-out is assessed with two questions. **Both must be
answered, and Q2 must be answered for each item.**

| | Question | Level |
|---|---|---|
| **Q1** | Does a documented process of human review or editorial control exist, in force at the time of publication? | System |
| **Q2** | For this specific item, was the named editor a person with authority to stop publication? | Item |

**Q1 alone is not evidence.** Establishing that a process exists — including
spot-checking a sample of items against it — establishes the process, not the
accountability for any particular item. Where Q1 is satisfied and Q2 is not
evidenced at item level, the assessed verdict is **NEEDS-EVIDENCE** and the
finding reads:

> "Control exists, item accountability not evidenced."

This is a threshold for *evidence*, not a legal test. Whether a given
arrangement satisfies Article 50(4) is a question for the client's counsel.

## 3. The two requirements this log must satisfy

### 3.1 The named editor must hold authority to stop publication

Article 50(4) places responsibility on a person holding it **for the
publication of the content**. A named reviewer who could comment, suggest or
sign off on quality — but could not withhold the item — does not carry that
responsibility, and naming them does not evidence the carve-out.

Each entry therefore records the editor's authority and its basis: the role
definition, delegation record or editorial policy that gives that person the
power to stop the item going out. A name on its own is not enough.

Where review is performed by someone without that authority, the entry is still
worth keeping — but it evidences a quality process, not the carve-out.

### 3.2 Every published item needs its own entry

Editorial responsibility attaches to the publication of *the content*, so the
evidence is per item. One standing statement covering a publication, a section,
a date range or a content type does not evidence any individual item within it.

**Gaps revert the claim to unevidenced.** An item published without its own
entry is not covered by the carve-out, and is assessed as undisclosed
AI-generated text regardless of how complete the surrounding process is. Where
gaps are systemic rather than isolated, the Q1 process claim itself is also
unevidenced — a process that is not followed is not in force.

The remedy for a gap is not a backfilled entry written from memory. It is
either a contemporaneous record that already exists elsewhere (a CMS revision
history, an approval workflow record, a dated mail thread), cited in the entry,
or labelling the item.

### 3.3 A log begins with a scope entry, never with its first item

The **first entry** in the log is a scope statement, recording **two separate
fields** — not one sentence that mixes them:

- **Covers:** what the log records — which publications, sections or content
  types its entries can evidence;
- **Kept since:** the date from which entries have been maintained. This
  field fixes the start of the retention clock, and it is the part that
  cannot be reconstructed later: a coverage statement can be corrected
  against the publication record at any time, but a retention start date
  attested after the fact is just a claim;

plus **why it begins there** — typically that the process was established on
that date, and that items published before it are outside the evidenced
period.

The two fields must be separate because they fail differently. An assessor
can test "Covers" against what was actually published; "Kept since" can only
be tested against the log itself, so it has to have been written down at the
start.

Without a scope entry, the log's silence is ambiguous: an item with no entry
could be a gap, could predate the process, or could be out of scope, and the
log cannot say which. The scope entry bounds the claim explicitly — items
published before the Kept-since date are **NEEDS-EVIDENCE** (*"control exists,
item accountability not evidenced"*), not covered and not backfilled. A log whose
first entry is a content item makes an implicit claim about everything
published before it, and an implicit claim is an unevidenced one.

When assessing a client's log under §4, check the scope entry first: an item
sampled from outside the stated scope or before the Kept-since date is assessed as
unlabelled AI-generated text unless labelled, and that is the correct outcome —
not a defect in the log.

## 4. Using this in an engagement

An **Article 50 Quick Check** cannot reach any of this. Q2 is not observable
from outside: a scan can see that a carve-out is claimed and that an editor is
named, but not who signed off a given item or whether they could have stopped
it. A claimed carve-out with a named editor is therefore **NEEDS-EVIDENCE**,
never PASS — see
[`products/article50-quick-check/RUNBOOK.md`](../products/article50-quick-check/RUNBOOK.md),
Step 5.

In an **Expert AI Governance Report** engagement, this log is the artefact
requested for `trn_03` where the client relies on the carve-out. Assess it by
sampling items from the client's published output and looking for the
corresponding entries — not by sampling the log and looking for items. Sampling
the log only shows that the entries which exist are well-formed; it cannot
surface the items that have none.

---

## 5. Client template

Give the client §5 on its own. Everything above is our assessment guidance.

> ### Editorial review log
>
> Keep this log **only if** you rely on the Article 50(4) editorial exemption
> rather than labelling your AI-generated public-interest content. If you label
> the content, you do not need this log.
>
> **Two things make an entry count:**
>
> 1. **The editor named must be able to stop publication.** Record who reviewed
>    the item and what gives them the authority to withhold it — a role
>    definition, a delegation record, or your editorial policy. Someone who can
>    only comment or advise does not carry editorial responsibility for the
>    publication.
> 2. **Every published item needs its own entry.** A standing statement about
>    how your organisation reviews content does not cover any individual item.
>    An item with no entry is treated as undisclosed AI-generated text, however
>    good the surrounding process is.
>
> If you find gaps, do not reconstruct entries from memory. Either cite a
> contemporaneous record that already exists — CMS revision history, an approval
> workflow, a dated mail thread — or label the item.
>
> **Start the log with a scope entry, never with your first item.** Before any
> item entry, record **two separate fields** — not one sentence:
>
> - **Covers:** what the log records — which publications, sections or
>   content types.
> - **Kept since:** the date from which entries have been maintained. Write
>   this down at the start: it fixes when your retention period begins, and
>   unlike coverage it cannot be reconstructed later.
>
> Add why the log begins on that date — usually that your review process came
> into force then. Items published before the Kept-since date are not covered
> by this log — label them, or cite a contemporaneous record that already
> exists. The scope entry is what makes the log's silence readable: without
> it, an item with no entry could be a gap, could predate the process, or
> could be out of scope, and no one can tell which.
>
> | Field | What to record |
> |---|---|
> | Item reference | Permanent URL or CMS ID |
> | Title | As published |
> | Published at | Date, time, time zone |
> | AI involvement | Drafted by AI / AI-assisted / no AI involvement |
> | Public-interest content? | Yes / No — the duty attaches to text informing the public on matters of public interest |
> | Labelled as AI-generated? | Yes / No — if yes, the carve-out is not being relied on |
> | Reviewing editor | Name and role |
> | Authority to stop publication | Yes / No, and what establishes it |
> | Review completed before publication? | Yes / No, with date and time |
> | Outcome of review | Published as drafted / changed before publication — summarise the changes |
> | Where the underlying record is held | System and location of the contemporaneous evidence |
>
> **Example row** (illustrative, not a model answer):
>
> | | |
> |---|---|
> | Item reference | `https://example.org/news/2026-08-14-grid-outage` |
> | Title | Regional grid outage: what we know |
> | Published at | 2026-08-14 09:12 (UTC+03) |
> | AI involvement | AI-assisted — first draft generated, rewritten by desk |
> | Public-interest content? | Yes |
> | Labelled as AI-generated? | No — exemption relied on |
> | Reviewing editor | `[name]`, News Editor |
> | Authority to stop publication | Yes — Editorial Policy §4.2, News Editor holds publication hold authority |
> | Review completed before publication? | Yes — 2026-08-14 08:47 (UTC+03) |
> | Outcome of review | Changed before publication — two unsourced figures removed |
> | Where the underlying record is held | CMS revision history, entry `rev-88213` |
>
> Retain entries for as long as the item stays published, and for as long
> afterwards as your records policy requires.
>
> **Where interpretation is required, consult your legal counsel.** This
> template records evidence; it does not determine whether the exemption
> applies to your content.
