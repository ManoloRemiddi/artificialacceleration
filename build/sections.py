# -*- coding: utf-8 -*-
"""Bottom sections: per-lab streams and the evidence ledger.
Generated from the same dataset as the charts so nothing drifts."""

# ---- the deceleration ledger: what was said, and what shipped next ----
EVIDENCE = [
 dict(colour="anthropic", title="From a call to a delay", quotes=[
   ("Anthropic floats a worldwide <b>“temporary pause”</b> on AI development. Four days later it releases <b>Claude Fable 5 and Mythos 5</b>, a new tier above Opus.",
    "5 and 9 June 2026 · Quartz / The Guardian"),
   ("Its chief executive writes that labs <b>“must slow the pace”</b> at which model capabilities improve.",
    "12 September 2026 · TechCrunch"),
   ("Anthropic says it delayed training its next model by <b>“at least six weeks”</b>, to January, to improve its safeguards.",
    "30 November 2026 · Dario Amodei / AP"),
 ], foot="The delay is to training the next model, not to releases: Fable 5.2, Opus 5.6 and Sonnet 5.6 all shipped in November and December."),
 dict(colour="openai", title="Paused twice, still shipping", quotes=[
   ("OpenAI says it will <b>“slow down development on Astra”</b>, then that it <b>“temporarily slowed the pace of scaling”</b>, with a two-week pause in part of its training.",
    "7 and 18 August 2026 · Axios, OpenAI"),
   ("It <b>pauses training</b> of its latest models a second time, until “additional safeguards” are in place.",
    "26 September 2026 · AP"),
 ], foot="The pauses were real, and measured in weeks. GPT-6 shipped between them, and GPT-6.1, 6.2 and 6.3 followed by 11 December."),
 dict(colour="xai", title="Acceleration, announced in advance", quotes=[
   ("Musk promises Grok 4.7 <b>“within a minimum of 3 weeks”</b> of 4.6, and xAI's roadmap lists seven models in training, with Grok 5 at <b>10 trillion parameters</b>.",
    "12 August 2026 · Wikipedia / roadmap coverage"),
   ("On Anthropic's call to slow the pace, he replies <b>“Dario is right”</b>. No change to Grok was announced.",
    "12 September 2026 · TechCrunch"),
 ], foot="Grok 4.7 landed on 21 September, 40 days after 4.6."),
 dict(colour="meta", title="The labs that said nothing", paras=[
   "We found no statement about slowing down from Meta, DeepSeek, Alibaba, Moonshot or Z.ai.",
   "The talk of pacing comes from the labs at or near the top of the index. The ones behind them have not joined it.",
 ]),
 dict(colour="qwen", title="__GAP_TITLE__", paras=["__GAP_1__", "__GAP_2__"]),      # computed at build time from the scores
]

INSTITUTIONAL = [
 ("US pre-release review", "GPT-5.6 Sol previewed to trusted partners under a government process, 26 June 2026."),
 ("Export controls", "Fable 5 and Mythos 5 suspended for foreign nationals 12 June 2026, redeployed 1 July."),
 ("Trusted-access programmes", "Project Glasswing, Cyber Verification, Life Sciences Verification."),
 ("Purpose-built safety-gated models", "GPT-5.6 Cyber / Daybreak Red &amp; Blue, 7 August 2026."),
]

METHOD = [
 "<b>Unit of analysis:</b> releases per lab, not per model family. Counting Opus 5 → Opus 5.5 hides Fable 5.1, Sonnet 5 and Opus 5 in between.",
 "<b>Dates</b> come from the Artificial Analysis model ledger plus lab announcements, cross-checked against each other.",
 "<b>Scores</b> are the Artificial Analysis Intelligence Index at that model's max-effort variant, exactly as measured. The index was rebuilt on 27 October 2026 (v4.3 to v5): only current models were re-scored, and the two scales do not convert (one model moved 3 points, another 26). So the page keeps both, v5 for today and v4.3 for the history, and never mixes them.",
 "<b>Confirmed:</b> GPT-6 shipped as Astra, Sol and Luna only; a Terra model arrived with GPT-6.1, on 26 October 2026.",
 "<b>Changed by this data:</b> Muse Spark 1.3 (2 Sep) and Grok 4.3 (30 Apr) were missing from the first pass of this page.",
]
