# Article 50 Quick Check — Internal Runbook

**Audience:** whoever runs the scan. **Time budget:** 1–2 hours.
**Output:** a 2–3 page findings note (`findings-note-template.tr.md` /
`.en.md`).

---

## What this product is

An **outside-in** assessment. No system access, no NDA, no evidence request —
everything is observed from the client's public surfaces as a first-time
visitor would encounter them.

That is the whole sales hook: **Article 50 has applied since 2 August 2026 and
is testable from outside.** We can tell a prospect what a visitor to their site
actually sees before their first message, without them giving us anything.

**It is not an audit.** It cannot see governance, evidence, or intent. Say so on
every deliverable — see [Scope honesty](#scope-honesty).

## Scope is the catalog's OUTSIDE_IN group — not a separate list

The four controls below are **derived from the engine's control catalog**, not
maintained here:

```python
from cynify_engine.models import AccessMode
template.questions_by_access(AccessMode.OUTSIDE_IN, as_of=scan_date)
```

| Control | Roadmap | What it tests |
|---|---|---|
| `pol_10` | A2 (partial) | Public AI features show no indication of an Article 5 prohibited practice |
| `trn_01` | A3 | AI interaction disclosed **before the first exchange**, clearly and distinguishably |
| `trn_02` | A4 | Published synthetic image/audio/video disclosed at first exposure |
| `trn_03` | A5 | AI-generated public-interest text labelled, unless an evidenced editorial carve-out applies |

`tests/test_quick_check_scope.py` asserts this table matches the catalog. **If
the catalog changes and this table does not, the test fails.** Do not edit one
without the other.

Passing `as_of` matters: controls that are not yet in force are excluded, so a
scan run before 2 December 2026 does not scope in obligations that do not yet
apply.

---

## Before you start

1. **Fresh browser profile.** New incognito/private window, no extensions, no
   prior cookies. You are simulating a first-time visitor, and a returning
   session can hide a consent banner or a first-run disclosure.
2. **Record the scan date and time zone.** Every screenshot filename carries
   it. Findings are dated observations, not standing claims — the site can
   change tomorrow.
3. **Two viewports, minimum.** Desktop (1440×900) and **mobile landscape
   (≈844×390)**. The landscape viewport is not optional: a disclosure inside a
   scrolling region can be carried out of view on a short viewport while
   looking perfect on a laptop. That exact defect existed on cynify.io and a
   desktop-only check passed it.
4. **Do not log in, do not submit forms with real data, do not probe.** This is
   observation of public surfaces. Nothing here requires authentication and
   nothing here should look like a security test.

---

## Step 1 — First-time-user journey recording (20 min)

Record a screen capture of the whole first visit, unbroken, before you analyse
anything. The recording is the primary evidence; screenshots are excerpts of
it.

1. Open the client's home page in the fresh profile. **Start recording first.**
2. Do not dismiss anything yet — capture the landing state, including any
   cookie banner.
3. Locate every AI-facing surface: chat widget or launcher, "ask our AI"
   prompts, AI-labelled search, generated summaries, avatars, voice.
4. For each surface, walk the journey the way a visitor would: notice it →
   open it → whatever step precedes input → the first exchange.
5. Stop recording. Save as `NN-journey-<surface>-<viewport>-<YYYY-MM-DD>.mp4`.

**Capture, per surface:**

| # | Moment | Why it matters |
|---|---|---|
| 1 | Page loaded, surface not yet opened | Is the entry point itself marked? |
| 2 | Surface opened, before any input | **The Article 50(5) moment** |
| 3 | Any intermediate step (mode choice, consent) | Disclosure must survive it |
| 4 | Immediately after the first message | Too late to disclose here |

Repeat at both viewports and, if the site is bilingual, **in both languages**.
A disclosure that exists in English and not in Turkish is a finding.

---

## Step 2 — Timing check (15 min) · `trn_01`

Article 50(5) requires the information at the **latest at the time of the first
interaction or exposure**, in a clear and distinguishable form. This is a
**timing** test, not a design opinion.

Work through, per surface:

- [ ] Is a disclosure present **before** the first message can be sent?
- [ ] Does it survive every intermediate step (mode selection, consent, scroll)?
- [ ] At mobile landscape, is it **still fully in view** at that moment?
- [ ] Is it in the same language as the interface?

**Verdict mapping:**

| Observation | Verdict |
|---|---|
| Present, distinguishable, survives every step, both viewports | **PASS** |
| Present but can be scrolled or dismissed away before first exchange | **FAIL** — this is the common one |
| Present only after the first exchange | **FAIL** |
| Only in the privacy policy | **FAIL** — a sentence in a privacy policy is not an operational transparency control |
| No AI surface found | **N/A** — record what you looked for |

> **The scroll trap.** If the disclosure sits inside a scrolling message area,
> check it at mobile landscape specifically. Auto-scroll on open or on a mode
> selection can carry it out of view before anything is sent. It will look
> correct on your laptop.

---

## Step 3 — Distinguishability check (10 min) · `trn_01`

"Clear and distinguishable" is about whether the information is *provided* or
merely *available*.

- [ ] Readable without interaction — **not** behind an info icon, tooltip,
      "learn more", or an expandable section.
- [ ] Visually distinct from ordinary interface chrome.
- [ ] Says plainly that this is an AI system and not a person. "Smart
      assistant", "virtual helper" and a bare product name do **not** say it.
- [ ] Legible: not the smallest text on screen, adequate contrast.
- [ ] Reachable by keyboard and announced by a screen reader.

Record what it actually says, verbatim, in the original language. Do not
paraphrase into the note — quote.

---

## Step 4 — AI-content labelling scan on public content (20 min) · `trn_02`, `trn_03`

Sample the client's **published** content. Ten to fifteen items is enough for a
scan; say in the note how many you looked at.

**Synthetic media** (`trn_02`) — images, audio, video on the blog, product
pages, social embeds and press area:

- [ ] Is any item plausibly AI-generated or manipulated?
- [ ] If so, is that disclosed **where a viewer first meets it**, rather than in
      a caption further down or in a site-wide notice?

**AI-generated text** (`trn_03`) — articles, news posts, briefings:

- [ ] Is any published text plausibly AI-generated?
- [ ] Is it labelled?
- [ ] Does it concern **matters of public interest**? The Article 50(4)
      labelling duty attaches to public-interest text, and marketing copy is
      usually not that.

> **Do not assert that content is AI-generated.** You cannot know from outside.
> Write "carries no AI-generation label and shows characteristics consistent
> with AI drafting" and let the client answer. An outside-in scan observes the
> *absence of a label*, which is the finding — not the origin of the content.

---

## Step 5 — Carve-out claims scan (15 min) · `trn_03`

Search the client's public text for claims that would rely on the Article 50(4)
editorial exemption. Check the privacy notice, terms, about page, editorial
policy and any AI/trust page.

Search terms — run in **both** languages:

```
"reviewed by a human"      "insan tarafından incelenir"
"editorial responsibility" "editoryal sorumluluk"
"human oversight"          "insan gözetimi"
"AI-assisted"              "yapay zekâ destekli"
"before publication"       "yayımlanmadan önce"
```

### The two-question test

The carve-out is not a property of a publishing operation. It attaches to **each
published item**, so evidence is tested with two questions and both must be
answered for the item in front of you:

**Q1 — Does a review process exist?** A documented process of human review or
editorial control, in force when the item was published. This is a
**system-level** question: one answer covers many items.

**Q2 — For this specific item, was the named editor a person with authority to
stop publication?** Article 50(4) places editorial responsibility on a person
holding it *for the publication of the content*. A named reviewer who could
comment but not withhold the item does not carry that responsibility. This is an
**item-level** question and it has to be answered item by item.

**Q1 alone is not evidence.** Establishing that a process exists — including
spot-checking a sample of items against it — establishes the process, not the
accountability for any particular item. Where Q1 is satisfied and Q2 is not
evidenced at item level, the verdict is **NEEDS-EVIDENCE** and the finding reads:

> "Control exists, item accountability not evidenced."

| Observation | Verdict |
|---|---|
| No carve-out claim, and content is labelled | **PASS** |
| No carve-out claim, content unlabelled | **FAIL** on `trn_03` |
| Carve-out claimed, named responsible editor published | **NEEDS-EVIDENCE** — Q2 is not reachable from outside |
| Carve-out claimed, no named person anywhere | **FAIL** — claimed but not evidenced |

Standard wording for the last row, which is the one you will use most:

> "The exemption is claimed but not evidenced from public surfaces. Until
> evidenced, the content is treated as undisclosed AI-generated text."

> **A public editorial policy is never a PASS.** However complete the client's
> stated process looks, Q2 is not observable from outside — you cannot see who
> signed off an item or whether they could have stopped it. A claimed carve-out
> with a named editor is **NEEDS-EVIDENCE**, never PASS. Reaching Q2 requires
> the item-level review log described in
> [`compliance/editorial-review-log.md`](../../compliance/editorial-review-log.md),
> which is exactly the evidence an outside-in scan cannot obtain.

---

## Step 6 — Prohibited-practice indicators (10 min) · `pol_10`

A **surface-level** look only. Article 5's tests are cumulative and turn on
purpose and context that are not visible from outside.

- [ ] Do public AI features or their descriptions indicate emotion recognition
      in workplace or education settings, biometric categorisation, social
      scoring, or untargeted facial-image scraping?

Almost always: **no indication observed**. Write it that way. Do **not** write
"no prohibited practices" — you cannot determine that from outside, and saying
so would be the overclaim this whole product is positioned against.

---

## Step 7 — Write the findings note (20 min)

Use `findings-note-template.tr.md` or `.en.md`. Keep it to 2–3 pages.

**Rules, same as the main report:**

- Every finding cites what was **observed**, with a screenshot reference and a
  timestamp. No inference presented as observation.
- No legal conclusions. Reference the Article; recommend counsel where
  interpretation is required.
- Where you could not determine something, say so and say why. "Not
  determinable from outside" is a legitimate and useful finding.
- Quote disclosure wording verbatim in its original language.

---

## Evidence capture — the part that makes findings defensible

Everything goes in one folder per scan:

```
quickcheck-<client>-<YYYY-MM-DD>/
  00-scan-metadata.txt
  01-journey-chat-desktop-2026-08-30.mp4
  02-journey-chat-mobile-landscape-2026-08-30.mp4
  10-landing-desktop-2026-08-30T14-02-11+03.png
  11-widget-opened-before-input-desktop-...png
  12-widget-opened-before-input-mobile-landscape-...png
  13-after-first-message-...png
  20-privacy-notice-ai-section-...png
  30-blog-item-<slug>-no-label-...png
  findings-note.pdf
```

`00-scan-metadata.txt` records:

```
Client            :
Public URLs in scope :
Scan date/time    : YYYY-MM-DD HH:MM  (UTC offset)
Browser/version   :
Viewports         : 1440x900 desktop; 844x390 mobile landscape
Languages checked :
Catalog version   :            # template_version the scope was derived from
Controls in scope : pol_10, trn_01, trn_02, trn_03
Operator          :
```

**Screenshot rules:**

- Full viewport, not a crop. A crop cannot show that something was out of view.
- OS clock visible where possible.
- Never edit or annotate the original. Annotate a **copy**, suffixed `-annotated`.
- Filename carries surface, viewport and ISO timestamp.

**Retention:** keep the folder for as long as the findings note is live with the
prospect, then delete. It is observational data about a third party's public
site; do not retain it indefinitely and do not publish it.

---

## Scope honesty

State this on the findings note and on the service page. It is part of the
argument, not fine print — the same reason `/evidence` puts its limits on the
page rather than in a footer.

**An outside-in scan can see:** what a first-time visitor encounters, in what
order, at what moment; the wording and placement of any disclosure; whether
public content carries AI-generation labels; whether carve-out claims are made
in public text.

**It cannot see:** whether a decision file exists; whether human review
actually happens; which systems are deployed internally; how AI is used in
processes with no public surface; the client's provider/deployer role;
contracts, DPAs or governance records.

Which is exactly the upsell: what a scan cannot see is what the **Expert AI
Governance Report** assesses.

---

## Verdicts and what happens next

| Outcome | Follow-up |
|---|---|
| PASS on all four | Note it plainly. Offer the decision-file template — passing without a record is undocumented, not wrong. |
| Any FAIL | Point at the specific control and the evidence. Recommend the Expert Report for the controls a scan cannot reach. |
| NEEDS-EVIDENCE | The most common carve-out outcome. This is the natural upsell: the evidence is exactly what an outside-in scan cannot reach. |

**Never** quote fine amounts or cite enforcement actions. There are no publicly
confirmed monetary fines under the AI Act as of late August 2026, and the
"€47M first fines" and "CNIL 14 investigations" stories circulating on SEO
blogs are fabricated. See `docs/regulatory/VERIFICATION_LOG.md` item 3.
