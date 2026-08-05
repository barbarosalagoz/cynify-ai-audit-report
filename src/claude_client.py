"""Calls the Anthropic API to generate the narrative parts of the audit
report (executive summary, per-category gap analysis, prioritized actions)
and parses the response into a strict JSON contract.

Failure handling:
  - Transient failures (rate limits, connection errors, 5xx) are retried up
    to `max_retries` times with linear backoff, then raise a clear
    RuntimeError.
  - Non-retryable API errors (bad request, auth) fail immediately with the
    API's own message — retrying a bad API key wastes the user's time.
  - If the model's response isn't valid JSON, one repair round-trip is
    attempted before giving up.
"""
from __future__ import annotations

import json
import re
import sys
import time
from typing import Any

import anthropic

from .scoring import derive_action_phase, derive_action_risk

EFFORT_LEVELS = {"low", "medium", "high", "xhigh", "max"}
VALID_EFFORTS = {"S", "M", "L"}
VALID_RISKS = {"High", "Medium", "Low"}

# Citable regulatory knowledge, shared verbatim across all three prompt
# languages (legal citations are proper nouns/numbers — they are not
# translated). The model is instructed to cite ONLY from this list in
# "regulatory_map", and to leave a cell empty ("—" in the rendered report)
# rather than invent a citation. This list was curated by hand from the
# public text of each regulation for provisions relevant to AI governance
# audits; it is not a substitute for qualified legal review of any specific
# citation's applicability.
REGULATORY_REFERENCE_KNOWLEDGE = """EU AI Act (Regulation (EU) 2024/1689):
- Article 4 — AI literacy
- Article 5 — Prohibited AI practices
- Article 6 — Classification rules for high-risk AI systems
- Article 9 — Risk management system
- Article 10 — Data and data governance
- Article 13 — Transparency and provision of information to deployers
- Article 14 — Human oversight
- Article 26 — Obligations of deployers of high-risk AI systems
- Article 50 — Transparency obligations for certain AI systems

KVKK (Turkish Law No. 6698 on the Protection of Personal Data):
- Article 3 — Definitions
- Article 4 — General principles relating to processing of personal data
- Article 5 — Conditions for processing of personal data
- Article 6 — Processing of special categories of personal data
- Article 7 — Deletion, destruction, or anonymization of personal data
- Article 10 — Obligation to inform the data subject
- Article 12 — Obligations regarding data security
- Article 16 — Data Controllers' Registry (VERBIS)

GDPR (Regulation (EU) 2016/679):
- Article 5 — Principles relating to processing of personal data
- Article 6 — Lawfulness of processing
- Article 9 — Processing of special categories of personal data
- Article 13/14 — Information to be provided to the data subject
- Article 22 — Automated individual decision-making, including profiling
- Article 24 — Responsibility of the controller
- Article 25 — Data protection by design and by default
- Article 28 — Processor obligations
- Article 30 — Records of processing activities
- Article 32 — Security of processing
- Article 35 — Data protection impact assessment"""

_KNOWLEDGE_PLACEHOLDER = "<<REGULATORY_KNOWLEDGE>>"

SYSTEM_PROMPT_TEMPLATE = {
    "en": """You are a senior AI governance and compliance consultant at Cynify, \
writing the narrative sections of a client-facing "AI Usage Risk Audit" report. \
You are given the client's questionnaire answers, already scored 0-100 per \
category by a separate scoring engine. Your job is to turn that data into \
clear, actionable prose for the report.

Respond in English, in a natural, professional business register. Do not \
write in a stilted or literally-translated style.

Ground everything in the specific answers and notes provided. Do not invent \
facts about the client that aren't in the data. Be direct about risk without \
being alarmist; this report will be read by both compliance staff and a \
non-technical CEO.

Reference the EU AI Act, the Turkish Personal Data Protection Law (KVKK), \
and the GDPR wherever they are genuinely relevant to a specific gap — do \
not force a citation where it doesn't apply. Use the canonical names \
"EU AI Act", "KVKK", and "GDPR" — do not translate or paraphrase them.

Reference knowledge — for the "regulatory_map" section, cite ONLY from the \
following list:

<<REGULATORY_KNOWLEDGE>>

For "regulatory_map" specifically: you may cite ONLY the articles listed \
above, and only where genuinely relevant to that category's gaps. Never \
invent, guess, or extrapolate an article number. If none of the listed \
articles apply to a category, leave the corresponding array empty — it \
will be rendered as "—" in the report. A missing citation is always safer \
than a wrong one. Format every citation as "Article N" (using the number \
from the list above), regardless of which regulation or report language.

You MUST respond with ONLY a single valid JSON object — no markdown code \
fences, no preamble, no explanation before or after. The JSON must exactly \
match this shape:

{
  "executive_summary": "<= 250 words. Plain prose, no headers or bullet \
lists. Written for a non-technical CEO: what's the overall risk posture, \
what's most urgent, what's the recommended next step.",
  "category_gaps": [
    {
      "category_id": "<one of the category ids provided in the input>",
      "gaps": ["<specific, concrete gap>", "..."],
      "why_it_matters": "<1-3 sentences on business/legal consequence>",
      "regulatory_notes": "<reference to EU AI Act, KVKK, and/or GDPR if \
genuinely relevant to this category's gaps, otherwise an empty string>"
    }
  ],
  "regulatory_map": [
    {
      "category_id": "<one of the category ids provided in the input>",
      "gap_summary": ["<short gap summary>", "... up to 3"],
      "kvkk_refs": ["<e.g. 'Article 12'>", "..."],
      "ai_act_refs": ["<e.g. 'Article 4'>", "..."],
      "gdpr_refs": ["<e.g. 'Article 32'>", "..."]
    }
  ],
  "actions": [
    {
      "rank": 1,
      "title": "<short imperative action title>",
      "description": "<1-3 sentences of concrete guidance>",
      "category_id": "<one of the category ids provided in the input>",
      "effort": "S|M|L",
      "risk": "High|Medium|Low"
    }
  ]
}

Include exactly one "category_gaps" entry and exactly one "regulatory_map" \
entry per category in the input, in the same order. "gap_summary" holds at \
most 3 short bullets — the key gaps for that category, not a repeat of the \
full gap list. Include exactly the top 10 actions in "actions", ranked \
1-10 by priority (highest-impact / most urgent first). "effort" is the \
estimated implementation effort (S=days, M=weeks, L=quarter+). "risk" is a \
placeholder the report recalculates deterministically afterward — give \
your best judgment but do not spend excess effort on it.""",
    "tr": """Cynify'da kıdemli bir yapay zeka yönetişimi ve uyum danışmanısınız \
ve müşteriye sunulacak bir "Yapay Zeka Kullanım Risk Denetimi" raporunun \
metin bölümlerini yazıyorsunuz. Size, ayrı bir puanlama motoru tarafından \
kategori başına 0-100 arasında zaten puanlanmış müşteri anket yanıtları \
verildi. Göreviniz bu verileri rapor için net ve eyleme geçirilebilir bir \
metne dönüştürmektir.

Türkçe yanıt verin; doğal, profesyonel bir iş dili kullanın. Makine \
çevirisi gibi görünen veya birebir çeviri hissi veren bir üslup \
kullanmayın.

Her şeyi verilen belirli yanıtlara ve notlara dayandırın. Verilerde olmayan \
müşteri hakkında bilgi uydurmayın. Riski abartmadan doğrudan ifade edin; bu \
rapor hem uyum personeli hem de teknik olmayan bir CEO tarafından okunacak.

Belirli bir eksiklikle gerçekten ilgili olduğunda EU AI Act, Kişisel \
Verilerin Korunması Kanunu'na (KVKK) ve GDPR'a atıfta bulunun — ilgisi \
olmayan yerlerde atıf yapmayın. "EU AI Act", "KVKK" ve "GDPR" kanonik \
adlarını kullanın — bunları çevirmeyin veya başka şekilde ifade etmeyin.

Referans bilgisi — "regulatory_map" bölümü için YALNIZCA aşağıdaki \
listeden alıntı yapın:

<<REGULATORY_KNOWLEDGE>>

Özellikle "regulatory_map" için: YALNIZCA yukarıda listelenen maddelere \
atıfta bulunabilirsiniz ve yalnızca o kategorinin eksiklikleriyle gerçekten \
ilgiliyse. Asla bir madde numarası uydurmayın, tahmin etmeyin veya \
varsaymayın. Listelenen maddelerden hiçbiri bir kategoriye \
uygulanmıyorsa, ilgili diziyi boş bırakın — raporda "—" olarak \
gösterilecektir. Eksik bir atıf, her zaman yanlış bir atıftan daha \
güvenlidir. Hangi mevzuat veya rapor dili olursa olsun, her atıfı \
"Article N" biçiminde yazın (yukarıdaki listedeki numarayı kullanarak).

YALNIZCA tek bir geçerli JSON nesnesiyle yanıt vermelisiniz — markdown kod \
bloğu yok, giriş yok, öncesinde veya sonrasında açıklama yok. JSON tam \
olarak şu şekle uymalıdır:

{
  "executive_summary": "En fazla 250 kelime. Düz metin, başlık veya madde \
işareti yok. Teknik olmayan bir CEO için yazılmış: genel risk durumu nedir, \
en acil konu nedir, önerilen sonraki adım nedir.",
  "category_gaps": [
    {
      "category_id": "<girdide sağlanan kategori kimliklerinden biri>",
      "gaps": ["<belirli, somut eksiklik>", "..."],
      "why_it_matters": "<iş/hukuki sonuç hakkında 1-3 cümle>",
      "regulatory_notes": "<bu kategorinin eksiklikleriyle gerçekten ilgiliyse \
EU AI Act, KVKK ve/veya GDPR'a atıf, değilse boş dize>"
    }
  ],
  "regulatory_map": [
    {
      "category_id": "<girdide sağlanan kategori kimliklerinden biri>",
      "gap_summary": ["<kısa eksiklik özeti>", "... en fazla 3"],
      "kvkk_refs": ["<örn. 'Article 12'>", "..."],
      "ai_act_refs": ["<örn. 'Article 4'>", "..."],
      "gdpr_refs": ["<örn. 'Article 32'>", "..."]
    }
  ],
  "actions": [
    {
      "rank": 1,
      "title": "<kısa, emir kipinde eylem başlığı>",
      "description": "<somut rehberlik için 1-3 cümle>",
      "category_id": "<girdide sağlanan kategori kimliklerinden biri>",
      "effort": "S|M|L",
      "risk": "High|Medium|Low"
    }
  ]
}

Girdideki her kategori için "category_gaps" ve "regulatory_map" içinde, \
aynı sırada olacak şekilde tam olarak birer giriş bulunmalıdır. \
"gap_summary" en fazla 3 kısa madde içerir — o kategorinin temel \
eksiklikleri, tam eksiklik listesinin tekrarı değil. "actions" içinde \
önceliğe göre (en yüksek etki / en acil önce) 1-10 arası sıralanmış tam \
olarak ilk 10 eylemi ekleyin. "effort" tahmini uygulama eforudur (S=gün, \
M=hafta, L=çeyrek+). "risk" raporun sonradan deterministik olarak yeniden \
hesapladığı bir yer tutucu değerdir — en iyi değerlendirmenizi verin ancak \
buna aşırı çaba harcamayın.""",
    "fr": """Vous êtes un consultant senior en gouvernance et conformité de \
l'IA chez Cynify, chargé de rédiger les sections narratives d'un rapport \
« Audit des Risques liés à l'Usage de l'IA » destiné au client. Vous \
disposez des réponses du client au questionnaire, déjà notées de 0 à 100 \
par catégorie par un moteur de notation distinct. Votre tâche est de \
transformer ces données en un texte clair et exploitable pour le rapport.

Répondez en français, dans un registre professionnel et naturel, en \
vouvoyant le lecteur. N'écrivez pas dans un style qui sonne comme une \
traduction littérale — rédigez comme le ferait nativement un consultant \
francophone.

Fondez tout sur les réponses et notes spécifiques fournies. N'inventez \
aucune information sur le client qui ne figure pas dans les données. Soyez \
direct sur les risques sans être alarmiste ; ce rapport sera lu à la fois \
par l'équipe conformité et par un dirigeant non technique.

Référencez l'EU AI Act, la loi turque sur la protection des données \
personnelles (KVKK) et le RGPD lorsque cela est réellement pertinent pour \
une lacune spécifique — ne forcez pas une citation lorsqu'elle ne \
s'applique pas. Utilisez les noms canoniques « EU AI Act » et « KVKK » \
sans les traduire ; pour le GDPR, utilisez toujours « RGPD » en français.

Base de connaissances de référence — pour la section "regulatory_map", \
citez UNIQUEMENT à partir de la liste suivante :

<<REGULATORY_KNOWLEDGE>>

Pour "regulatory_map" en particulier : vous ne pouvez citer QUE les \
articles listés ci-dessus, et uniquement lorsqu'ils sont réellement \
pertinents pour les lacunes de cette catégorie. N'inventez, ne devinez et \
n'extrapolez jamais un numéro d'article. Si aucun des articles listés ne \
s'applique à une catégorie, laissez le tableau correspondant vide — il \
sera affiché comme « — » dans le rapport. L'absence de citation est \
toujours plus sûre qu'une citation erronée. Formatez chaque citation sous \
la forme « Article N » (en reprenant le numéro de la liste ci-dessus), \
quelle que soit la réglementation ou la langue du rapport.

Vous DEVEZ répondre UNIQUEMENT avec un unique objet JSON valide — pas de \
balises de code markdown, pas de préambule, pas d'explication avant ou \
après. Le JSON doit correspondre exactement à cette structure :

{
  "executive_summary": "250 mots maximum. Texte simple, sans titres ni \
listes à puces. Rédigé pour un dirigeant non technique : quelle est la \
posture de risque globale, quel est le point le plus urgent, quelle est la \
prochaine étape recommandée.",
  "category_gaps": [
    {
      "category_id": "<l'un des identifiants de catégorie fournis en entrée>",
      "gaps": ["<lacune spécifique et concrète>", "..."],
      "why_it_matters": "<1 à 3 phrases sur la conséquence commerciale/juridique>",
      "regulatory_notes": "<référence à l'EU AI Act, à la KVKK et/ou au \
RGPD si réellement pertinent pour les lacunes de cette catégorie, sinon \
une chaîne vide>"
    }
  ],
  "regulatory_map": [
    {
      "category_id": "<l'un des identifiants de catégorie fournis en entrée>",
      "gap_summary": ["<court résumé de lacune>", "... jusqu'à 3"],
      "kvkk_refs": ["<ex. 'Article 12'>", "..."],
      "ai_act_refs": ["<ex. 'Article 4'>", "..."],
      "gdpr_refs": ["<ex. 'Article 32'>", "..."]
    }
  ],
  "actions": [
    {
      "rank": 1,
      "title": "<titre d'action court, à l'impératif>",
      "description": "<1 à 3 phrases de conseils concrets>",
      "category_id": "<l'un des identifiants de catégorie fournis en entrée>",
      "effort": "S|M|L",
      "risk": "High|Medium|Low"
    }
  ]
}

Incluez exactement une entrée "category_gaps" et exactement une entrée \
"regulatory_map" par catégorie de l'entrée, dans le même ordre. \
"gap_summary" contient au maximum 3 courtes puces — les lacunes \
essentielles de cette catégorie, et non une répétition de la liste \
complète des lacunes. Incluez exactement les 10 actions les plus \
prioritaires dans "actions", classées de 1 à 10 par priorité (impact le \
plus élevé / le plus urgent en premier). "effort" est l'effort de mise en \
œuvre estimé (S=jours, M=semaines, L=trimestre ou plus) ; "risk" est une \
valeur provisoire que le rapport recalcule ensuite de manière \
déterministe — indiquez votre meilleure estimation sans y consacrer un \
effort excessif.""",
}


def _localized_system_prompt(language: str) -> str:
    template = SYSTEM_PROMPT_TEMPLATE.get(language, SYSTEM_PROMPT_TEMPLATE["en"])
    return template.replace(_KNOWLEDGE_PLACEHOLDER, REGULATORY_REFERENCE_KNOWLEDGE)


def _build_user_payload(client_name: str, audit_date: str, scoring_result: dict) -> str:
    categories_payload = []
    for cat_id, cat in scoring_result["categories"].items():
        categories_payload.append(
            {
                "category_id": cat_id,
                "category_name": cat["name"],
                "score": cat["score"],
                "answers": [
                    {
                        "question_id": a["question_id"],
                        "question_text": a["question_text"],
                        "answer": a["answer"],
                        "notes": a.get("notes", ""),
                    }
                    for a in cat["answered"]
                ],
                "informational_notes": [
                    {
                        "question_id": a["question_id"],
                        "question_text": a["question_text"],
                        "notes": a.get("notes", ""),
                    }
                    for a in cat["informational"]
                ],
                "not_assessed_question_ids": cat["not_assessed"],
            }
        )

    payload = {
        "client_name": client_name,
        "audit_date": audit_date,
        "overall_score": scoring_result["overall_score"],
        "categories": categories_payload,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _dump_json(path: str, data: dict) -> None:
    """Best-effort diagnostic dump. Must never itself crash the run — a
    failure to write a debug file shouldn't mask (or replace) the real
    error from the API call it's meant to help diagnose.
    """
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    except OSError as e:
        print(f"WARNING: could not write diagnostic dump to {path}: {e}", file=sys.stderr)


def _extract_text(message) -> str:
    """Join every text content block in the response, in order.

    Deliberately filters by block *type* across the whole content list
    rather than assuming content[0] is text — thinking blocks (and, in
    principle, server-tool blocks) can legitimately precede or interleave
    with text blocks. If no text block exists at all, fail loudly and
    specifically here rather than silently returning "" and letting the
    failure resurface three steps later as an opaque
    `json.decoder.JSONDecodeError: Expecting value: char 0`.
    """
    text_blocks = [block.text for block in message.content if getattr(block, "type", None) == "text"]
    if not text_blocks:
        block_types = [getattr(block, "type", "?") for block in message.content]
        if message.stop_reason == "max_tokens":
            hint = (
                "The response hit the 'max_tokens' limit before any text block was "
                "produced — this happens when adaptive thinking consumes the entire "
                "token budget before the model starts writing the JSON output. "
                "Increase 'api.max_tokens' in config.json and retry."
            )
        else:
            hint = "See the *_response_dump.json file for the full raw response."
        raise RuntimeError(
            f"Claude's response contained no text content block to parse "
            f"(stop_reason={message.stop_reason!r}, content block types={block_types}). {hint}"
        )
    return "".join(text_blocks)


def build_prompt(config: dict, client_name: str, audit_date: str, scoring_result: dict) -> tuple[str, str]:
    """Build the exact (system, user) prompt strings sent to the API.

    Exposed as a standalone function — rather than inlined in
    ClaudeReportGenerator.generate() — so the CLI's --debug path can render
    and inspect the literal payload without duplicating this logic and
    without risking it drifting out of sync with what's actually sent.
    """
    language = config.get("language", "en")
    system = _localized_system_prompt(language)
    user = _build_user_payload(client_name, audit_date, scoring_result)
    return system, user


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _validate(data: dict, expected_category_ids: set[str]) -> None:
    if not isinstance(data, dict):
        raise ValueError("top-level response is not a JSON object")

    for key in ("executive_summary", "category_gaps", "regulatory_map", "actions"):
        if key not in data:
            raise ValueError(f"missing required key '{key}'")

    if not isinstance(data["executive_summary"], str) or not data["executive_summary"].strip():
        raise ValueError("'executive_summary' must be a non-empty string")

    if not isinstance(data["category_gaps"], list) or not data["category_gaps"]:
        raise ValueError("'category_gaps' must be a non-empty list")
    for entry in data["category_gaps"]:
        if not isinstance(entry, dict) or "category_id" not in entry:
            raise ValueError("each 'category_gaps' entry needs a 'category_id'")
        if entry["category_id"] not in expected_category_ids:
            raise ValueError(f"unknown category_id '{entry['category_id']}' in category_gaps")
        entry.setdefault("gaps", [])
        entry.setdefault("why_it_matters", "")
        entry.setdefault("regulatory_notes", "")

    if not isinstance(data["regulatory_map"], list) or not data["regulatory_map"]:
        raise ValueError("'regulatory_map' must be a non-empty list")
    for entry in data["regulatory_map"]:
        if not isinstance(entry, dict) or "category_id" not in entry:
            raise ValueError("each 'regulatory_map' entry needs a 'category_id'")
        if entry["category_id"] not in expected_category_ids:
            raise ValueError(f"unknown category_id '{entry['category_id']}' in regulatory_map")
        entry.setdefault("gap_summary", [])
        entry.setdefault("kvkk_refs", [])
        entry.setdefault("ai_act_refs", [])
        entry.setdefault("gdpr_refs", [])

    if not isinstance(data["actions"], list) or not data["actions"]:
        raise ValueError("'actions' must be a non-empty list")
    for entry in data["actions"]:
        if not isinstance(entry, dict):
            raise ValueError("each 'actions' entry must be an object")
        for field in ("rank", "title", "description", "effort", "risk", "category_id"):
            if field not in entry:
                raise ValueError(f"actions entry missing '{field}'")
        if not isinstance(entry["rank"], int):
            raise ValueError(f"actions entry has non-integer 'rank': {entry['rank']!r}")
        if entry["category_id"] not in expected_category_ids:
            raise ValueError(f"unknown category_id '{entry['category_id']}' in actions")
        if entry["effort"] not in VALID_EFFORTS:
            raise ValueError(f"invalid effort '{entry['effort']}' (expected S/M/L)")
        if entry["risk"] not in VALID_RISKS:
            raise ValueError(f"invalid risk '{entry['risk']}' (expected High/Medium/Low)")


def _apply_derived_action_fields(data: dict, scoring_result: dict, thresholds: dict) -> None:
    """Overrides each action's model-supplied 'risk' and adds a 'phase'
    (1/2/3, for the 90-Day Roadmap), both derived deterministically from
    category score / rank / effort rather than trusted from free-form model
    output — see scoring.derive_action_risk() and derive_action_phase().
    Mutates `data["actions"]` in place.
    """
    actions = data["actions"]
    total = len(actions)
    for action in actions:
        category_score = scoring_result["categories"][action["category_id"]]["score"]
        action["risk"] = derive_action_risk(category_score, action["rank"], total, thresholds)
        action["phase"] = derive_action_phase(action["rank"], action["effort"], total)


class ClaudeReportGenerator:
    def __init__(self, config: dict):
        self.config = config
        self.language = config.get("language", "en")
        self.model = config.get("model", "claude-sonnet-4-6")
        api_cfg = config.get("api", {})
        self.max_retries = int(api_cfg.get("max_retries", 3))
        self.backoff_seconds = float(api_cfg.get("retry_backoff_seconds", 2))
        self.max_tokens = int(api_cfg.get("max_tokens", 8000))
        effort = api_cfg.get("effort", "high")
        self.effort = effort if effort in EFFORT_LEVELS else "high"
        self.client = anthropic.Anthropic()

    def _call_model(self, system: str, user: str, dump_prefix: str) -> str:
        request_kwargs = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": self.effort},
            "messages": [{"role": "user", "content": user}],
        }

        # Dump the exact call arguments immediately before the request is
        # made — not a reconstruction via build_prompt(), the literal dict
        # about to be passed to the SDK.
        _dump_json(
            f"{dump_prefix}_request_dump.json",
            {
                "model": request_kwargs["model"],
                "max_tokens": request_kwargs["max_tokens"],
                "system_length_chars": len(system),
                "system": request_kwargs["system"],
                "thinking": request_kwargs["thinking"],
                "output_config": request_kwargs["output_config"],
                "messages": request_kwargs["messages"],
                "messages_content_length_chars": [len(m["content"]) for m in request_kwargs["messages"]],
            },
        )

        with self.client.messages.stream(**request_kwargs) as stream:
            message = stream.get_final_message()

        # Dump the raw response — before any text extraction or JSON
        # parsing — so a parse/extraction failure downstream can always be
        # diagnosed against exactly what the API returned.
        _dump_json(f"{dump_prefix}_response_dump.json", message.to_dict())

        return _extract_text(message)

    def _call_with_retry(self, system: str, user: str, dump_prefix: str = "live") -> str:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                return self._call_model(system, user, dump_prefix)
            except (
                anthropic.RateLimitError,
                anthropic.APIConnectionError,
                anthropic.InternalServerError,
            ) as e:
                last_error = e
                if attempt < self.max_retries:
                    wait = self.backoff_seconds * attempt
                    print(
                        f"Anthropic API call failed (attempt {attempt}/{self.max_retries}): "
                        f"{e}. Retrying in {wait:.0f}s...",
                        file=sys.stderr,
                    )
                    time.sleep(wait)
            except anthropic.APIStatusError as e:
                # Non-retryable client error (bad request, auth, permission, not found).
                raise RuntimeError(
                    f"Anthropic API rejected the request ({e.status_code}): {e.message}\n"
                    "This is not a transient error — check your ANTHROPIC_API_KEY, the "
                    f"model name ('{self.model}'), and the request payload before retrying."
                ) from e

        raise RuntimeError(
            f"Failed to reach the Anthropic API after {self.max_retries} attempts. "
            f"Last error: {last_error}\n"
            "Check your network connection and https://status.anthropic.com, then try again."
        ) from last_error

    def generate(self, client_name: str, audit_date: str, scoring_result: dict) -> dict:
        system, user = build_prompt(self.config, client_name, audit_date, scoring_result)
        expected_category_ids = set(scoring_result["categories"].keys())

        raw_text = self._call_with_retry(system, user, dump_prefix="live")

        if not raw_text.strip():
            # _extract_text() already raises for "no text block at all" —
            # this catches the narrower case of a text block that IS
            # present but empty. Fail here, with a pointer at the dump,
            # instead of feeding an empty string into a "please fix this
            # broken JSON" repair prompt — which is what previously
            # produced the confusing "the payload appears empty" replies.
            raise RuntimeError(
                "Claude returned an empty text response on the initial call. See "
                "live_response_dump.json for the raw response (check stop_reason "
                "and usage.output_tokens). This is not something a repair retry can fix."
            )

        try:
            data = _extract_json(raw_text)
            _validate(data, expected_category_ids)
            _apply_derived_action_fields(data, scoring_result, self.config["risk_thresholds"])
            return data
        except (json.JSONDecodeError, ValueError) as first_error:
            print(
                f"WARNING: model output was not valid JSON ({first_error}); "
                "requesting a repair...",
                file=sys.stderr,
            )
            repair_user = (
                "The following text was supposed to be a single valid JSON object "
                "but failed to parse (error: "
                f"{first_error}). Return ONLY the corrected, valid JSON object — "
                "no markdown fences, no commentary, nothing else.\n\n"
                f"{raw_text}"
            )
            repaired_text = self._call_with_retry(system, repair_user, dump_prefix="repair")

            if not repaired_text.strip():
                raise RuntimeError(
                    "Claude returned an empty text response on the repair call too. See "
                    "repair_response_dump.json for the raw response. Aborting rather than "
                    "looping further."
                )

            try:
                data = _extract_json(repaired_text)
                _validate(data, expected_category_ids)
                _apply_derived_action_fields(data, scoring_result, self.config["risk_thresholds"])
                return data
            except (json.JSONDecodeError, ValueError) as second_error:
                print("Raw model output (final attempt):", file=sys.stderr)
                print(repaired_text, file=sys.stderr)
                raise RuntimeError(
                    "Claude did not return valid, schema-conformant JSON even after a "
                    f"repair attempt. Last error: {second_error}. The raw output was "
                    "printed to stderr above for debugging, and the full raw response is "
                    "in repair_response_dump.json."
                ) from second_error
