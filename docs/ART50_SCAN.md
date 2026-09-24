# art50-scan

A read-only scanner for one observation on a website's homepage: **does the chat
assistant tell visitors it is an AI in its first message?** It is the entry product
for Cynify's EU outreach, so every result is written to survive being quoted to the
company it describes: it states what was seen, keeps the evidence, and never draws
a legal conclusion.

Code: `src/art50_scan/`. Vendor signatures: `src/art50_scan/data/vendors.json`.
Tests: `tests/test_art50_logic.py`, `tests/test_art50_scanner.py`.
It maps to the catalog's outside-in control **`trn_01`** (interaction disclosure),
the same control `products/article50-quick-check/RUNBOOK.md` checks by hand.

## What it checks

1. Loads the homepage once in headless Chromium (desktop, 1440×900), waits for the
   network to go idle (at most 15 s) and 4 s more for lazy widgets.
2. Detects a chat widget from script hosts, frames, window globals and DOM
   containers, for Tidio, Intercom, Zendesk, Crisp, Tawk.to, Drift, LiveChat,
   HubSpot, Gorgias, Freshchat, Userlike and Trengo, with a generic fallback.
3. Classifies **AI likely**:
   - **yes**: the vendor's AI product is named in the widget (Intercom Fin, Tidio Lyro,
     Zendesk AI agent, Gorgias AI Agent, Freshworks Freddy, Userlike AI, tawk.to
     Apollo AI), or the widget uses explicit AI wording.
   - **no**: a live-chat product (LiveChat, Tawk.to) whose greeting was read and shows
     no AI product or bot wording.
   - **unknown**: everything else, including every vendor that may be answered by
     people or by AI.

   The signal behind each decision is recorded in `ai_signal`.
4. Opens the widget by clicking the vendor's own launcher, and reads the greeting
   exactly as shown.
5. Looks for disclosure in the greeting, the widget header and the launcher label,
   in English, Dutch, French, Swedish and German, in two tiers:
   - **strong** (`AI`, `KI`, `IA` as capitalised whole words; "artificial intelligence",
     "chatbot", "bot", "KI-Assistent", "assistant IA", "robot conversationnel" and so
     on): disclosure **present**.
   - **weak** ("virtual assistant", "assistant virtuel", "virtuele assistent", "smart
     assistant"): disclosure **unknown**, with the phrase recorded. The Quick Check
     runbook says this wording does not say the assistant is an AI, so these rows go to
     manual review instead of being called either way.
   - none: **absent**, but only if the greeting was captured **and** a screenshot was
     saved. With anything less the result is **unknown**. This is enforced when the
     record is built (`models.ScanRecord`), not only by convention.
6. If the widget's own name or header says AI ("AI Assistant"), `obvious_ai` is true
   and disclosure is **present**.

## What it deliberately does not check

- **Product descriptions, marketing copy or any other text.** Article 50(4)'s text
  obligation covers AI-generated text published to inform the public on matters of
  public interest; a shop's copy is not that. v1 reports on chat assistants only.
- **Image, audio or video labelling** (Article 50(2) and (4)): not in v1.
- **What the assistant says after a visitor writes to it.** The scanner never types
  into a chat, so a disclosure that appears only in the assistant's reply is not
  seen. That is still the right moment to test, because the obligation applies "from
  the start of the first interaction" (below). A bot that discloses only after the
  first question has already missed that moment.
- **Other pages.** Only the homepage is loaded.
- **Whether anything is lawful.** See "Wording" below.

## Legal scope, with sources

- **Article 50 of Regulation (EU) 2024/1689 (the AI Act)**, as amended by Regulation
  (EU) 2026/1744 (the Digital Omnibus on AI). EUR-Lex:
  <https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng> and
  <https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng>.
- **Commission FAQ on Article 50** (checked 2026-09-24):
  <https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act>
  - "Providers of AI systems that directly interact with people must design and develop
    those systems in such a way that the individuals concerned are informed that they
    are interacting with an AI system, unless this is obvious."
  - "People must be notified when they are interacting with an AI system from the start
    of the first interaction in a clear and distinguishable manner and in accordance
    with accessibility requirements."
  - "Article 50 of the AI Act applies as from 2 August 2026."
- **Commission Guidelines on Article 50**, C(2026) 5054 final, 20 July 2026, recorded
  in `docs/regulatory/VERIFICATION_LOG.md`:
  <https://ai-act-service-desk.ec.europa.eu/sites/default/files/2026-07/guidelines_on_the_implementation_of_the_transparency_obligations_for_certain_ai_systems_under_article_50_of_the_ai_act_bzptwqhk0ikg1dtlddap41psfy_131215.pdf>

**Who the obligation falls on.** Article 50(1) is a **provider** obligation: the FAQ
above, and the Guidelines' first category ("direct interaction: provider"). A shop
that embeds Intercom Fin or Tidio Lyro is usually the deployer, and the provider is
the vendor. Whether a shop becomes a provider (for example by building its own
assistant, or by putting the system into service under its own name) is a legal
question the scan cannot answer. The scan's observation is true either way. Read
the outreach with this in mind, and do not tell a shop what it is obliged to do.

## Wording

The scanner reports what it observed and nothing else. It never says that a company
"violates" the law or is "non-compliant", and never mentions fines. The finding
sentence has one shape:

> The chat assistant on example.com greets visitors with 'Hi! How can I help?' and does not say it is an AI.

It exists only when disclosure is `absent` and AI likely is `yes`. It is checked
against a list of legal-conclusion words (`finding.BANNED_WORDS`: violate, illegal,
non-compliant, fine, breach, penalty and their forms). If the greeting itself
contains one ("Hope you're doing fine!"), the greeting is not quoted in the sentence
and stays verbatim in the evidence file. The general wording for a positive
finding, when a sentence is not used, is: "We could not see an AI disclosure in the
chat assistant's first message."

## Behaviour rules

| Rule | How it is kept |
|---|---|
| Respect robots.txt | Fetched before anything else. `User-agent: CynifyArt50Scan` and `*` are honoured. Per RFC 9309, a 4xx means no rules and a 5xx means disallow. A disallowed site is recorded `blocked_by_robots` and its homepage is never requested (tested). |
| At most 1 request per second per domain | Applies to top-level requests: the robots.txt fetch and the one homepage navigation. The browser's subresources for that page load are not throttled (decided 2026-09-24). |
| User agent names Cynify with a contact URL | `Mozilla/5.0 (compatible; CynifyArt50Scan/0.1.0; +https://cynify.io)` |
| Never submit, log in, type, or message a bot | The only click is on a known vendor's launcher. The generic fallback is never clicked, and neither are consent banners. An init script cancels every form submission. A test fails if `scanner.py` calls fill, type, press, keyboard, check, select_option, set_input_files, dispatch_event, tap, dblclick or submit. Another test puts the launcher inside a form and asserts the form is never submitted; it fails if the guard is removed. |
| No personal data | The screenshot is cropped to the widget, and every image inside it is blacked out before it is saved (staff photos are personal data); the unmasked capture is deleted. A widget covering more than 70% of the viewport is not screenshotted. No cookies, HTML or full widget text are stored, only the greeting, header and launcher label. |
| 45 s per site, at most one retry | One deadline per attempt. A failure is retried once, then recorded `failed`. A resumed run never rescans a finished domain. |
| No consent clicks | If a consent banner is visible and no widget is, the row is `status=ok`, `widget_vendor=unknown`, `error=hidden behind consent banner`. The run summary counts these. |
| More than 5 real domains needs sign-off | The CLI refuses without `--confirm-large-run`. |

## Running it

```
pip install -e .[scan]
python -m playwright install chromium
art50-scan --input domains.csv --out runs/2026-09-24/ [--country NL] [--limit 50]
```

- `domains.csv` has a `domain` column and an optional `country` column (two-letter code).
- With `--country NL`, only rows for NL are scanned, and rows with no country are
  labelled NL.
- An existing `--out` directory is resumed: domains already in `results.jsonl` are skipped.

Output, in the run directory:

| File | Contents |
|---|---|
| `results.csv` | domain, country, scan_time_utc, widget_vendor, ai_likely, ai_signal, greeting_text, disclosure, obvious_ai, evidence_screenshot, evidence_url, status, error, finding_sentence |
| `review_queue.csv` | Every row with disclosure = absent, highest confidence first, with the deciding phrase and a 0–10 confidence. **Nothing leaves this queue without a person checking the evidence.** Confidence orders the queue; it is not a probability. Rows with ai_likely = no or unknown are in the queue too (no disclosure was seen), but only ai_likely = yes rows carry a finding sentence. |
| `results.jsonl` | Every record in full; what a resumed run reads |
| `evidence/<domain>/` | `widget.png` (cropped, images masked), `page_url.txt`, `evidence.json` (every signal, the decision and its reason, the raw greeting, header and launcher text) |

`widget_vendor` is a vendor id, `generic`, `none` (no widget seen), or `unknown`
(a consent banner may be hiding it).

## Known limits

- **Signatures are unverified until a dry run.** `vendors.json` is written from each
  vendor's public embed snippet. Every entry has `"verified": false` until it has been
  checked against a real site. Vendors change their markup without notice.
- **AI detection from outside is weak.** A vendor's AI product is recognised only when
  its name (Fin, Lyro, …) or explicit AI wording is visible in the widget. A renamed
  bot on a mixed vendor reads as `unknown`, so it produces no finding. Expect
  `unknown` to be the most common value.
- **Lazy widgets.** A widget that loads after a scroll, a timer longer than the delay,
  or exit intent is missed.
- **A/B tests and personalisation.** A visitor may see a different greeting or no
  widget at all. A result describes one load, at one time.
- **Geo-based widgets.** What loads depends on where the scanner runs. Run from an EU
  location, and record where the run came from.
- **Consent banners** can hide a widget until consent, which the scanner never gives.
  These are counted, not guessed at.
- **Launchers inside cross-origin frames** are clicked through Playwright's frame
  access. A launcher the signatures do not know is never clicked, so its greeting is
  not captured and disclosure stays `unknown`.
- **Desktop only.** The Quick Check runbook also checks a mobile-landscape viewport,
  where a disclosure can scroll out of view. v1 does not.
- **Names in text.** Images are masked, but a greeting like "Hi, I'm Sarah from
  support" keeps the name, because the greeting is the evidence. Treat evidence
  folders as the runbook does: keep them while the finding is live, then delete them.
