# Article 50 Quick Check — Findings Note

> **Fill-in template.** Replace every `[bracketed]` field. Delete these
> guidance blockquotes before sending. Target length 2–3 pages.

---

**Client:** `[organisation]`
**Surfaces in scope:** `[public URLs observed]`
**Scan date:** `[YYYY-MM-DD]` · **Time zone:** `[UTC±HH]`
**Viewports:** desktop `[1440×900]`, mobile landscape `[844×390]`
**Languages checked:** `[e.g. TR, EN]`
**Control catalog:** `[template_version]` · **Controls in scope:** `pol_10`, `trn_01`, `trn_02`, `trn_03`
**Prepared by:** `[name]`, Cynify

---

## What this is, and what it is not

This is an **external scan**, not an audit. Everything below was observed from
`[organisation]`'s public surfaces as a first-time visitor would encounter
them, on the date above. No system access was used and no information was
requested from `[organisation]`.

A scan of this kind **can** establish what a visitor meets, in what order and
at what moment; the wording and placement of any AI disclosure; whether public
content carries AI-generation labels; and whether claims relying on the
Article 50(4) editorial exemption appear in public text.

It **cannot** establish whether a decision file exists, whether human review
actually takes place, which AI systems are deployed internally, how AI is used
where there is no public surface, or what contractual and governance records
are held. Those require an evidence-based assessment.

Findings are dated observations, not standing statements: a public surface can
change the day after a scan.

**This note does not constitute legal advice.** It references the Article text
and records what was observed. Where interpretation is required — in
particular whether a given system or piece of content falls within Article 50
at all — consult legal counsel.

## Summary

| Control | What it tests | Verdict |
|---|---|---|
| `trn_01` | AI interaction disclosed before the first exchange | `[PASS / FAIL / N-A]` |
| `trn_02` | Synthetic media disclosed at first exposure | `[PASS / FAIL / N-A]` |
| `trn_03` | AI-generated public-interest text labelled, or carve-out evidenced | `[PASS / FAIL / NEEDS-EVIDENCE / N-A]` |
| `pol_10` | No public indication of an Article 5 prohibited practice | `[PASS / NEEDS-REVIEW / N-A]` |

`[One or two sentences. State the most consequential observation plainly. No
severity language beyond the verdicts above.]`

---

## 1. Interaction disclosure and timing — `trn_01`

**Article 50(5)** requires that a person is informed at the latest at the time
of the first interaction or exposure, in a clear and distinguishable form.
Placement is therefore a timing question rather than a design preference.

**Surface observed:** `[e.g. support chat widget, bottom-right launcher]`

**What a first-time visitor encounters:**

| Step | State | Disclosure visible? | Evidence |
|---|---|---|---|
| 1. Page loads | `[...]` | `[Yes / No]` | `[10-landing-...png]` |
| 2. Surface opened | `[...]` | `[Yes / No]` | `[11-widget-opened-...png]` |
| 3. `[intermediate step]` | `[...]` | `[Yes / No]` | `[...]` |
| 4. First message sent | `[...]` | `[Yes / No]` | `[13-after-first-...png]` |

**Wording observed,** verbatim, in the original language:

> `[exact text]`

**Mobile landscape (`[844×390]`):** `[what happened at the short viewport]`
`[12-widget-opened-before-input-mobile-landscape-...png]`

**Verdict:** `[PASS / FAIL]` — `[one sentence tied to what was observed]`

> If FAIL because the disclosure scrolls away: say so precisely. "The
> disclosure is present in the panel's initial state but sits inside the
> scrolling message area; at 844×390 it left the visible area when a
> conversation mode was selected, before any message was sent."

## 2. Synthetic media labelling — `trn_02`

**Sampled:** `[N]` published items across `[blog / product pages / social embeds]`.

`[What was found. If nothing appeared AI-generated, say: "No items in the
sample carried characteristics consistent with AI generation, and none carried
an AI-generation label. On that basis the control is not engaged from public
surfaces."]`

**Verdict:** `[PASS / FAIL / N-A]`

## 3. AI-generated text labelling and the editorial carve-out — `trn_03`

**Sampled:** `[N]` published `[articles / posts]`.

**Labelling observed:** `[...]`

**Carve-out claims found in public text:** `[quote, with source page]`

> The Article 50(4) exemption has two conditions, both required: the text has
> undergone human review or editorial control, **and** a natural or legal
> person holds editorial responsibility for the publication.

Because editorial responsibility attaches to *the publication of the content*,
the exemption is evidenced **per published item**, not once for the operation:

| Question | Level | Visible from outside? |
|---|---|---|
| **Q1** — Does a documented human review process exist? | System | `[Yes / No]` |
| **Q2** — For each item, is the named editor a person with authority to stop publication? | Item | `[Yes / No]` |

**Verdict:** `[PASS / FAIL / NEEDS-EVIDENCE]`

> Where a carve-out is claimed but no responsible person is named:
> "The exemption is claimed but not evidenced from public surfaces. Until
> evidenced, the content is treated as undisclosed AI-generated text. The
> review trail itself is not observable from outside — see §5."

> Where a review process is described but item-level accountability is not
> shown: "Control exists, item accountability not evidenced." A process that is
> stated, or sampled at system level, establishes the process — not who was
> accountable for a given item, or whether that person could have stopped its
> publication. Both are needed before the exemption is evidenced.

## 4. Prohibited-practice indicators — `pol_10`

`[Standard: "No indication of a practice prohibited under Article 5 was
observed in the public AI features or their published descriptions."]`

> Article 5's tests are cumulative and turn on purpose and context that are not
> visible from outside. This observation is not a determination that no
> prohibited practice exists.

**Verdict:** `[PASS / NEEDS-REVIEW]`

## 5. What this scan could not reach

Recorded so the boundary of the finding set is explicit:

- Whether an Article 50 decision file exists — placement rationale, approved
  wording, alternatives considered, approver, review trigger.
- Whether the human review behind any carve-out claim actually takes place,
  whether an entry is retained for each published item, and whether the editor
  named on it held authority to stop publication.
- AI systems with no public surface, and internal AI use in `[HR, recruitment,
  credit, operations …]`.
- Whether `[organisation]` acts as provider or deployer for each system, which
  changes which obligations attach.
- AI literacy measures, inventory completeness, vendor and data governance.

## 6. Suggested next steps

1. `[Most direct fix for the highest-consequence finding — usually placement or
   wording, and usually inexpensive.]`
2. `[Record the decision behind the disclosure: rationale, wording, alternatives,
   approver, review trigger.]`
3. `[Where a carve-out is claimed: name a responsible editor who holds
   authority to stop publication, record an entry per published item, or label
   the content.]`

**Where interpretation is required, consult legal counsel.** Cynify is not an
auditor, a certification body or a law firm, and this note is not a compliance
determination.

---

### Going further

The **Expert AI Governance Report** assesses what a scan cannot: the decision
file, the review trail, the AI inventory, literacy measures, vendor and data
governance — with each finding traced to its basis and gaps stated rather than
smoothed over. `[hello@cynify.io]`

---

*Cynify · `[legal entity]` · Prepared `[YYYY-MM-DD]` · Evidence folder:
`quickcheck-[client]-[YYYY-MM-DD]`*
