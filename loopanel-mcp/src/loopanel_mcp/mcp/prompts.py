from __future__ import annotations

STAKEHOLDER_DECK = """\
Using Loopanel MCP tools, build a stakeholder package IN CHAT.
{focus}
1) generate_chart (sentiment or themes) — show the PNG in the reply
2) generate_mindmap — paste Mermaid
3) generate_presentation — paste the markdown deck
4) End with top 3 insights + citations
"""

SENTIMENT_DEEP_DIVE = """\
Deep dive on {sentiment} signals IN CHAT.
1) find_quotes with sentiment={sentiment}
2) generate_chart about {sentiment} themes — show the PNG
3) generate_mindmap and generate_presentation
4) Product recommendations with citations
"""
