from __future__ import annotations

from loopanel_mcp.domain.models import ThemeDefinition

THEME_CATALOG: tuple[ThemeDefinition, ...] = (
    ThemeDefinition(
        id="peer-feedback",
        title="Peer feedback bias",
        summary=(
            "Reviews feel unfair when reviewers lack shared history "
            "or give vague guidance."
        ),
        keywords=(
            "bias",
            "peer",
            "review",
            "trainee",
            "feedback",
            "vague",
            "proactive",
            "paired",
            "coach",
        ),
    ),
    ThemeDefinition(
        id="onboarding",
        title="Onboarding friction",
        summary=(
            "Too many steps without progress cues; users want clarity "
            "on how far they are."
        ),
        keywords=("onboarding", "steps", "progress", "screens", "welcome", "tour"),
    ),
    ThemeDefinition(
        id="navigation",
        title="Navigation & settings",
        summary="Key preferences are hard to find; discovery relies on teammates.",
        keywords=("settings", "preferences", "buried", "notifications", "mute"),
    ),
    ThemeDefinition(
        id="trust-checkout",
        title="Trust & checkout",
        summary=(
            "Money flows and error states feel risky without plain-language "
            "reassurance."
        ),
        keywords=("transfer", "checkout", "error", "trustworthy", "retry", "support"),
    ),
    ThemeDefinition(
        id="what-works",
        title="What works",
        summary=(
            "Biometrics, clips, search, and coached feedback create delight "
            "and speed."
        ),
        keywords=(
            "biometric",
            "clip",
            "search",
            "highlight",
            "examples",
            "coach",
            "progress bar",
        ),
    ),
    ThemeDefinition(
        id="research-context",
        title="Research context",
        summary="Study setup, cadence, and participant mix for this round.",
        keywords=("quarter", "interviewed", "participants", "mid-level", "form", "sync"),
    ),
)

OTHER_THEME = ThemeDefinition(
    id="other",
    title="Other signals",
    summary="Additional quotes that did not strongly match a primary theme.",
    keywords=(),
)


def score_text(text: str, keywords: tuple[str, ...]) -> int:
    lowered = text.lower()
    return sum(1 for keyword in keywords if keyword.lower() in lowered)
