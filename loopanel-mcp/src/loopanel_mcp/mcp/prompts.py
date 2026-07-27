from __future__ import annotations

STAKEHOLDER_DECK = """\
Using Loopanel MCP tools, build a stakeholder package IN CHAT.
{focus}
1) list_projects then generate_chart (sentiment or themes) — show the PNG
2) generate_markmap — tell the user to open the http:// link
3) generate_presentation — paste the markdown deck
4) End with top 3 insights + citations (project name + quote ids)
5) Use note vs participant counts from tool output — never invent "N of M participants"
"""

SENTIMENT_DEEP_DIVE = """\
Deep dive on {sentiment} signals IN CHAT.
1) find_quotes with sentiment={sentiment}
2) generate_chart about {sentiment} themes — show the PNG
3) generate_markmap and generate_presentation
4) Recommendations only with citations; flag thin n; no severity claims unless tagged
"""

ABSENCE_CHECK = """\
Check whether anyone mentioned: {topic}
1) search_research / find_quotes for the topic
2) If zero matches, answer NO — do not invent quotes or soften into speculation
3) Optionally suggest a related tagged theme that DID appear (with cites)
"""

PRIORITIZE_DECISION = """\
Help prioritize: {question}
1) list_projects + synthesize_themes + find_quotes for each option in the question
2) Rank options by note frequency + negative sentiment from tools only
3) Cite quotes with study names
4) State note_count and participant_count from evidence fields
5) End with uncertainty / what we do NOT know (no severity field in data)
6) Do NOT say "you should ship X" as certainty — frame as research-backed recommendation
"""
