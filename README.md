# AI Debate — Multi-Model Debate Skill for Claude Code

Let multiple LLMs debate any topic. Zero API keys. One command.

## Quick Start

```
/debate "Should AI be open source?"
```

Claude Code spawns 3 sub-agents (opus, sonnet, haiku) with different stances. They debate. You get scored transcript + synthesis.

## Why This Exists

Other multi-LLM debate tools need API keys, MCP servers, or pip installs. This one is a **native Claude Code Skill** — copy one folder, done. Claude's built-in Agent tool does the heavy lifting.

| | This | Quorum | ARGUS | LLM-Debate |
|---|---|---|---|---|
| Zero config | Yes | No | No | No |
| No API key | Yes | No | No | No |
| No MCP server | Yes | No | Yes | Yes |
| N-party configurable | Yes | Yes | Yes | Yes |
| External models (GPT-4, etc.) | Optional | Yes | Yes | Yes |

## Installation

```bash
# Clone into Claude Code skills directory
git clone https://github.com/YOUR_USER/debate.git ~/.claude/skills/debate
```

Done. `/debate` is available immediately.

**Optional — external model support:**
```bash
pip install -r requirements.txt
# Add API keys to config.yaml
python debate_skill.py --api-mode --question "Your topic"
```

## Usage

### Skill Mode (Claude Code)

```bash
# Basic: 3 debaters, 6 rounds
/debate "Is remote work better than office?"

# 5 debaters with specific stances
/debate "Will quantum computing break encryption by 2030?" --agents 5

# Custom models per debater
/debate "Microservices vs monolith?" --models opus,sonnet,sonnet,haiku,fable --agents 5

# Deep debate: 8 rounds, high convergence bar
/debate "Should AGI development pause?" --turns 8 --threshold 0.9

# Save transcript
/debate "Is Web3 the future?" --output debate.md
```

### API Mode (Python — GPT-4, Claude API, etc.)

```bash
python debate_skill.py --api-mode --question "Should Mars colonization be prioritized?" --agents 4
```

Supports OpenAI, Anthropic, and any OpenAI-compatible endpoint.

## How It Works

```
User: /debate "Is AI art real art?"
            │
    ┌───────┼───────┐
    ▼       ▼       ▼
 [Opus]  [Sonnet] [Haiku]
  Pro      Con     Neutral
    │       │       │
    └───┬───┴───┬───┘
        ▼       ▼
    Round 2: Rebuttals
        │
        ▼
    Convergence? ──No──→ Round 3+
        │
       Yes
        │
        ▼
   Synthesizer (Opus)
        │
        ▼
   Final Report
```

Each debater is an independent Agent with its own model, stance, and personality. The moderator (main Claude) scores every response on 5 dimensions and tracks convergence.

### Scoring

| Criterion | Weight | Measures |
|-----------|--------|----------|
| Coherence | 25% | Logical structure, internal consistency |
| Evidence | 30% | Quality of reasoning, examples, data |
| Originality | 15% | Novel angles, creative insights |
| Persuasiveness | 20% | Rhetorical force, compelling framing |
| Clarity | 10% | Readability, conciseness |

### Convergence Detection

Debate ends early when scores stabilize (variance drops below threshold) AND arguments stop adding novelty. Avoids endless back-and-forth.

## Configuration

All in `config.yaml`:

```yaml
# Pre-configured debaters for skill mode (no CLI args needed)
skill_participants:
  - name: Advocate
    model: opus
    stance: pro
  - name: Critic
    model: sonnet
    stance: con
  - name: Arbiter
    model: sonnet
    stance: neutral

# Optional: external models for API mode
api_participants:
  - name: GPT4_Advocate
    type: openai
    model: gpt-4o
    api_key: sk-...
    stance: pro

discussion:
  max_turns: 6
  convergence_threshold: 0.85
  temperature: 0.7
```

## Available Stances

| Stance | Personality |
|--------|------------|
| `pro` | Advocates FOR the proposition |
| `con` | Argues AGAINST the proposition |
| `neutral` | Balanced evaluator |
| `skeptic` | Questions everything, demands proof |
| `pragmatist` | Focuses on practical feasibility |
| `optimist` | Sees best possible outcomes |
| `futurist` | Thinks in decades and centuries |
| `ethicist` | Evaluates through moral lens |
| `economist` | Analyzes incentives and trade-offs |
| `engineer` | Thinks in systems and constraints |

## File Structure

```
debate/
├── debate_skill.py    # Python script (API mode / dry-run)
├── ai_agent.py        # OpenAI + Anthropic API wrapper
├── config.yaml        # Configuration
├── requirements.txt   # Python deps (API mode only)
└── README.md
```

Skill definition lives at `~/.claude/skills/debate/SKILL.md`.

## Use Cases

- **Technical decisions** — pit opus/sonnet/haiku against each other, find blind spots
- **Research / writing** — generate multi-perspective arguments for papers
- **Learning** — different models explain a concept from different angles
- **Brainstorming** — 5+ stances collide, unexpected angles emerge
- **Entertainment** — watch different AI personas debate absurd topics

## License

MIT
