---
name: debate
description: Silent multi-model deliberation. Models analyze a question sequentially — each sees all previous models' analyses, can agree, disagree, or build on them. One pass, all silent. User sees only the final synthesis.
---

# Multi-Model Silent Deliberation

Models analyze a question in sequence. Each model sees what earlier models said — so they can genuinely agree, challenge, or refine. One pass. Silent. User sees only synthesis.

## Usage

```
/debate <question> [--agents N] [--models m1,m2,...]
```

Default: 3 agents, models = opus, sonnet, haiku.

## Process (ALL SILENT)

### Step 1: Sequential Analysis

Model 1 (highest tier) goes first — sees only the question.

```
Analyze this question honestly:
{question}

Provide your analysis, recommendation, reasoning, and uncertainties. Be direct.
```

Model 2 sees: question + Model 1's full analysis.

```
Analyze this question:
{question}

Another reviewer said:
{Model 1's full response}

Provide your own analysis. You may agree, disagree, or build on their points. 
If they made a strong argument you agree with, acknowledge it and add what they missed.
If they're wrong about something, say so and explain why.
Be direct.
```

Model 3 sees: question + Model 1 + Model 2.

```
Analyze this question:
{question}

Previous reviews:
{Model 1's response}
{Model 2's response}

Provide your own analysis. Where do you agree? Where do you disagree? 
What did both miss? What's the strongest recommendation you can make given everything above?
Be direct.
```

If more models, continue the pattern — each sees all prior responses.

### Step 2: Synthesize & Output

Produce ONLY the final conclusion. One paragraph, 150 words max. No sections. No bullet points. No "Model 1 said". No process narration.

If models agreed: state the consensus directly.
If models disagreed: state the majority view, then the dissenting view in one sentence.

That's it. Nothing else.

## Why Sequential

Blind parallel analysis has no real deliberation — models can't see each other's reasoning, so there's no mechanism for persuasion or convergence. Sequential analysis means Model 3 benefits from Model 1 and 2's thinking. Genuine agreement and genuine disagreement both become visible.

## Constraints

- One pass. Sequential, not parallel.
- No scores. No stances. No role-playing.
- All silent. User sees only synthesis.
- Each model must acknowledge strong points from earlier models.
- Each model must challenge weak points from earlier models.
- If all models independently reach the same conclusion, that's strong consensus. If they diverge, the synthesis must reflect that honestly.
