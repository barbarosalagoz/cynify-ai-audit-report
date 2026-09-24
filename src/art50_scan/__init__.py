"""art50-scan: a read-only scanner for one Article 50(1) observation.

It checks whether a chat assistant on a website's homepage tells visitors it is an
AI in its first message, and records what it saw with evidence. It never types
into a chat, never submits a form, never logs in, and never states a legal
conclusion. See docs/ART50_SCAN.md.
"""

__version__ = "0.1.0"

USER_AGENT = f"Mozilla/5.0 (compatible; CynifyArt50Scan/{__version__}; +https://cynify.io)"
ROBOTS_TOKEN = "CynifyArt50Scan"
CONTROL_ID = "trn_01"  # the catalog's Article 50 interaction-disclosure control (assessment_template.json)
