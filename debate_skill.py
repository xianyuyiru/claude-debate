"""
Enhanced Multi-Model Debate System — N-party configurable debate with API mode.

Supports:
  - N debaters (2-8) with flexible role/stance assignment
  - API mode: OpenAI + Anthropic models via API keys
  - Hybrid mode: combine with Claude Code Skill Agent mode
  - Configurable scoring, convergence, and output

Usage:
  python debate_skill.py --question "Your topic" --agents 4 --turns 6
  python debate_skill.py --api-mode --question "Your topic" --agents 3
  python debate_skill.py --config my_config.yaml --question "Your topic"
"""

import yaml
import json
import argparse
import sys
import time
import os
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from collections import Counter

# Fix Windows encoding for emoji characters
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Reuse existing AIAgent if available
try:
    from ai_agent import AIAgent, AgentConfig
    HAS_AI_AGENT = True
except ImportError:
    HAS_AI_AGENT = False


# ─── Data Classes ─────────────────────────────────────────────

@dataclass
class Participant:
    """A single debate participant."""
    name: str
    model: str                          # model identifier
    stance: str                         # pro | con | neutral | skeptic | pragmatist | ...
    personality: str                    # 1-2 sentence character description
    provider: str = "claude"            # claude | openai | anthropic
    api_key: Optional[str] = None
    speaking_order: int = 0


@dataclass
class DebateTurn:
    turn_number: int
    participant_name: str
    participant_stance: str
    response: str
    scores: Dict[str, float]
    overall_score: float
    timestamp: float = field(default_factory=time.time)


@dataclass
class DebateResult:
    question: str
    participants: List[Participant]
    turns: List[DebateTurn]
    synthesized_result: str
    best_argument: str
    best_participant: str
    convergence_reached: bool
    convergence_score: float
    total_turns: int


# ─── Stance & Personality Presets ──────────────────────────────

STANCE_PERSONALITIES = {
    "pro": "You passionately advocate FOR the proposition. Use evidence, optimism, and compelling vision. You believe in progress and positive outcomes.",
    "con": "You rigorously argue AGAINST the proposition. Focus on risks, hidden costs, unintended consequences, and practical obstacles.",
    "neutral": "You are the balanced evaluator. Weigh both sides fairly, identify the strongest arguments on each side, and resist taking an extreme position.",
    "skeptic": "You question EVERYTHING. Demand evidence, expose logical fallacies, challenge assumptions. Your default answer to any claim is 'prove it.'",
    "pragmatist": "You care about what WORKS in practice. Theory is fine, but implementation is what matters. Focus on feasibility, cost, timeline, and real-world constraints.",
    "optimist": "You see the best possible outcome. Focus on opportunities, breakthroughs, and human potential. Even problems are just solutions waiting to be found.",
    "futurist": "You think in decades and centuries. Today's debates are footnotes in a longer story. Extrapolate trends, imagine transformative possibilities.",
    "ethicist": "You evaluate through a moral lens. Rights, justice, fairness, dignity — these come before efficiency or convenience. Whom does this affect most?",
    "economist": "You analyze incentives, trade-offs, and opportunity costs. Every decision has a price. Focus on costs, benefits, markets, and resource allocation.",
    "engineer": "You think in systems and constraints. How would this actually be built? What are the technical requirements, failure modes, and edge cases?",
}

DEFAULT_STANCE_ORDER = ["pro", "con", "neutral", "skeptic", "pragmatist", "optimist", "futurist", "ethicist"]

DEBATER_NAMES = {
    "pro": ["Advocate", "Champion", "Proponent", "Vanguard"],
    "con": ["Critic", "Challenger", "Dissenter", "Contrarian"],
    "neutral": ["Arbiter", "Moderator", "Balancer", "Mediator"],
    "skeptic": ["Cynic", "Doubter", "Inquisitor", "Questioner"],
    "pragmatist": ["Realist", "Practitioner", "Operator", "Executor"],
    "optimist": ["Visionary", "Believer", "Idealist", "Dreamer"],
    "futurist": ["Oracle", "Forecaster", "Prophet", "Seer"],
    "ethicist": ["Moralist", "Guardian", "Conscience", "Judge"],
    "economist": ["Analyst", "Strategist", "Calculator", "Auditor"],
    "engineer": ["Architect", "Builder", "Maker", "Craftsman"],
}


# ─── Scoring Engine ────────────────────────────────────────────

class ScoringEngine:
    """Evaluates debate responses on 5 weighted criteria."""

    CRITERIA = {
        "coherence":       {"weight": 0.25, "desc": "Logical consistency and flow"},
        "evidence":        {"weight": 0.30, "desc": "Quality of reasoning and examples"},
        "originality":     {"weight": 0.15, "desc": "Novel angles and creative insights"},
        "persuasiveness":  {"weight": 0.20, "desc": "Rhetorical force and compelling framing"},
        "clarity":         {"weight": 0.10, "desc": "Readability and accessible language"},
    }

    @classmethod
    def score(cls, response: str) -> Dict[str, Any]:
        """Score a single response. Returns {scores: {criterion: float}, overall: float}."""
        scores = {}
        for criterion, meta in cls.CRITERIA.items():
            scores[criterion] = cls._score_criterion(response, criterion)

        total_weight = sum(m["weight"] for m in cls.CRITERIA.values())
        overall = sum(scores[c] * cls.CRITERIA[c]["weight"] for c in cls.CRITERIA) / total_weight

        return {"scores": scores, "overall": round(overall, 2)}

    @classmethod
    def _score_criterion(cls, text: str, criterion: str) -> float:
        """Heuristic scoring per criterion."""
        text_lower = text.lower()
        length = len(text)

        # Base score from length (longer = more substance, up to a point)
        base = min(length / 500 * 50, 50)

        if criterion == "coherence":
            connectors = ["because", "therefore", "however", "consequently", "thus", "since", "if", "then", "leads to", "results in"]
            connector_count = sum(1 for c in connectors if c in text_lower)
            return min(base + 15 + connector_count * 3 + text.count(".") * 1.5, 95)

        elif criterion == "evidence":
            evidence_words = ["study", "research", "data", "evidence", "example", "instance", "case", "shows", "demonstrates", "proven", "historically", "statistically"]
            ev_count = sum(1 for w in evidence_words if w in text_lower)
            # Named entity rough detection (capitalized multi-word phrases)
            named_entities = sum(1 for word in text.split() if word[0].isupper() if len(word) > 2)
            return min(base + 10 + ev_count * 4 + named_entities * 0.5, 95)

        elif criterion == "originality":
            words = text_lower.split()
            if len(words) < 10:
                return min(base + 10, 60)
            unique_ratio = len(set(words)) / len(words)
            # Reward diverse vocabulary
            return min(base + unique_ratio * 25, 90)

        elif criterion == "persuasiveness":
            persuasive_words = ["should", "must", "need", "important", "critical", "essential", "crucial", "imperative", "undeniable", "clear", "obvious", "compelling"]
            pw_count = sum(1 for w in persuasive_words if w in text_lower)
            # Rhetorical questions
            rhetorical = text.count("?")
            return min(base + 10 + pw_count * 3 + rhetorical * 2, 90)

        elif criterion == "clarity":
            sentences = [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]
            if not sentences:
                return min(base + 5, 60)
            avg_len = sum(len(s.split()) for s in sentences) / len(sentences)
            # Optimal sentence length: 15-25 words
            if 15 <= avg_len <= 25:
                return min(base + 30, 95)
            elif 10 <= avg_len <= 35:
                return min(base + 20, 80)
            else:
                return min(base + 10, 65)

        return min(base + 20, 70)


# ─── Convergence Detector ──────────────────────────────────────

class ConvergenceDetector:
    """Detects when a debate has reached a stable conclusion."""

    @classmethod
    def calculate(cls, turns: List[DebateTurn], threshold: float, min_turns: int) -> Tuple[bool, float]:
        """Returns (converged, convergence_score)."""
        if len(turns) < min_turns:
            return False, 0.0

        recent = turns[-3:] if len(turns) >= 3 else turns
        scores = [t.overall_score for t in recent]

        # Score stability
        mean_score = sum(scores) / len(scores)
        variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
        normalized_variance = min(variance / 400, 1.0)
        score_stability = 1 - normalized_variance

        # Argument overlap (are debaters repeating?)
        if len(turns) >= 2:
            last_two = turns[-2:]
            words_a = set(last_two[0].response.lower().split())
            words_b = set(last_two[1].response.lower().split())
            if words_a and words_b:
                overlap = len(words_a & words_b) / min(len(words_a), len(words_b))
            else:
                overlap = 0.0
        else:
            overlap = 0.0

        convergence = (score_stability + (1 - overlap)) / 2
        converged = convergence >= threshold

        return converged, round(convergence, 4)


# ─── Debate Orchestrator ───────────────────────────────────────

class DebateOrchestrator:
    """Orchestrates N-party debates with flexible participant configuration."""

    def __init__(self, participants: List[Participant], config: Dict[str, Any]):
        self.participants = sorted(participants, key=lambda p: p.speaking_order)
        self.config = config
        self.discussion = config.get("discussion", {})
        self.agents: Dict[str, Any] = {}  # name -> AIAgent (for API mode)

    def _get_agent(self, participant: Participant):
        """Get or create an AIAgent for API-mode participants."""
        if participant.provider == "claude":
            return None  # Handled by Skill/Agent tool

        if participant.name in self.agents:
            return self.agents[participant.name]

        if not HAS_AI_AGENT:
            raise RuntimeError("ai_agent module not available. Install with: pip install openai anthropic")

        provider_type = "openai" if participant.provider in ("openai",) else "anthropic"
        agent_config = AgentConfig(
            name=participant.name,
            type=provider_type,
            model=participant.model,
            api_key=participant.api_key or "",
            role=participant.stance,
            personality=participant.personality,
        )
        agent = AIAgent(agent_config)
        self.agents[participant.name] = agent
        return agent

    def run(self, question: str, api_mode: bool = False) -> DebateResult:
        """Run the full debate and return results."""
        turns: List[DebateTurn] = []
        context = ""
        convergence_reached = False
        convergence_score = 0.0

        max_turns = self.discussion.get("max_turns", 6)
        min_turns = self.discussion.get("min_turns_before_convergence", 3)
        threshold = self.discussion.get("convergence_threshold", 0.85)
        max_tokens = self.discussion.get("max_tokens", 2048)
        temperature = self.discussion.get("temperature", 0.7)

        total_speeches = max_turns * len(self.participants)
        speech_num = 0

        print(f"\n{'='*60}")
        print(f"DEBATE: {question}")
        print(f"{'='*60}")
        print(f"Participants ({len(self.participants)}):")
        for p in self.participants:
            print(f"  [{p.speaking_order}] {p.name} — {p.stance} ({p.model})")
        print(f"Max rounds: {max_turns} | Convergence threshold: {threshold}")
        print(f"{'='*60}\n")

        for round_num in range(1, max_turns + 1):
            print(f"\n─── Round {round_num} ───")

            for participant in self.participants:
                speech_num += 1

                prompt = self._build_prompt(question, round_num, participant, turns)
                response = self._generate_response(participant, prompt, context, max_tokens, temperature, api_mode)

                print(f"\n[{participant.name}] ({participant.stance}):")
                print(f"{response[:200]}{'...' if len(response) > 200 else ''}")

                scores = ScoringEngine.score(response)
                print(f"  Score: {scores['overall']}/100")

                turn = DebateTurn(
                    turn_number=speech_num,
                    participant_name=participant.name,
                    participant_stance=participant.stance,
                    response=response,
                    scores=scores["scores"],
                    overall_score=scores["overall"],
                )
                turns.append(turn)
                context = self._update_context(context, turn)

            # Check convergence after each complete round
            if round_num >= min_turns:
                converged, convergence_score = ConvergenceDetector.calculate(turns, threshold, min_turns * len(self.participants))
                if converged:
                    convergence_reached = True
                    print(f"\n✅ Convergence reached at round {round_num}! (score: {convergence_score:.2%})")
                    break

        if not convergence_reached:
            print(f"\n⚠️  Max rounds reached without convergence.")

        # Synthesize
        print(f"\n{'='*60}")
        print("SYNTHESIZING FINAL CONCLUSION...")
        print(f"{'='*60}")

        synthesized = self._synthesize(question, turns, api_mode)

        best_response, best_name = self._find_best(turns)

        return DebateResult(
            question=question,
            participants=self.participants,
            turns=turns,
            synthesized_result=synthesized,
            best_argument=best_response,
            best_participant=best_name,
            convergence_reached=convergence_reached,
            convergence_score=convergence_score,
            total_turns=len(turns),
        )

    def _build_prompt(self, question: str, round_num: int, participant: Participant, turns: List[DebateTurn]) -> str:
        """Build the debate prompt for a participant."""
        if round_num == 1 and len([t for t in turns if t.participant_name == participant.name]) == 0:
            return f"""The debate question is: "{question}"

This is your OPENING STATEMENT. You are speaking as {participant.name}.
Your stance: {participant.stance.upper()}

State your position clearly. Present your strongest initial arguments.
Be specific — use examples, analogies, and logical reasoning.
Keep your response focused and substantive (200-400 words)."""
        else:
            prior = self._summarize_prior_turns(turns, participant.name)
            return f"""The debate question is: "{question}"

Debate history:
{prior}

You are {participant.name} (stance: {participant.stance.upper()}).
This is Round {round_num}. Respond to the discussion:

1. Address specific points from other debaters — name them
2. Defend your position against criticisms
3. Introduce new angles or evidence if you have them
Keep your response focused (200-400 words)."""

    def _summarize_prior_turns(self, turns: List[DebateTurn], exclude_name: str) -> str:
        """Summarize prior debate turns for context."""
        lines = []
        for t in turns:
            if t.participant_name != exclude_name:
                lines.append(f"[{t.participant_name}] ({t.participant_stance}): {t.response[:150]}...")
            else:
                lines.append(f"[YOU — {t.participant_name}] (previous): {t.response[:150]}...")
        return "\n".join(lines) if lines else "(No prior arguments — you are the first speaker.)"

    def _generate_response(self, participant: Participant, prompt: str, context: str,
                           max_tokens: int, temperature: float, api_mode: bool) -> str:
        """Generate a response — either via Agent tool or API."""
        if api_mode:
            agent = self._get_agent(participant)
            if agent:
                return agent.generate_response(prompt, context, max_tokens, temperature)
            else:
                return f"[ERROR: No API agent available for {participant.name}]"
        else:
            # In skill mode, this is handled by the SKILL.md Agent tool calls
            # This placeholder allows the script to run in dry-run/test mode
            return (f"[SKILL MODE] {participant.name} would respond here with "
                    f"their {participant.stance} stance using model {participant.model}.\n\n"
                    f"Prompt: {prompt[:200]}...")

    def _update_context(self, context: str, turn: DebateTurn) -> str:
        """Append turn to debate context, truncating if too long."""
        entry = f"\n[{turn.participant_name}] ({turn.participant_stance}): {turn.response}\n"
        new_ctx = context + entry
        max_len = 6000
        if len(new_ctx) > max_len:
            new_ctx = new_ctx[-max_len:]
        return new_ctx

    def _synthesize(self, question: str, turns: List[DebateTurn], api_mode: bool) -> str:
        """Generate final synthesis."""
        summary = "\n".join([
            f"Turn {t.turn_number}: [{t.participant_name}] ({t.participant_stance}) — Score: {t.overall_score}/100\n  {t.response[:200]}..."
            for t in turns
        ])

        prompt = f"""You are the Debate Synthesizer. The debate question was: "{question}"

Full debate transcript:
{summary}

Produce a comprehensive synthesis:

## Final Synthesis

### Summary of Positions
(Brief summary of each debater's core argument)

### Points of Agreement
(What did debaters agree on?)

### Points of Disagreement
(What remained contested?)

### Strongest Arguments
(The most compelling points made, and by whom)

### Conclusion
(A balanced final answer, drawing on the best reasoning from all sides)

### Confidence
(High/Medium/Low — how settled this conclusion feels?)"""

        # Try to use a synthesizer agent if in API mode
        if api_mode:
            synthesizer = None
            for p in self.participants:
                if p.stance == "neutral":
                    synthesizer = p
                    break
            if synthesizer:
                agent = self._get_agent(synthesizer)
                if agent:
                    return agent.generate_response(prompt, max_tokens=1024, temperature=0.5)

        return f"[SKILL MODE] Synthesis would be generated by a synthesizer Agent.\n\nPrompt:\n{prompt[:500]}..."

    def _find_best(self, turns: List[DebateTurn]) -> Tuple[str, str]:
        """Find the highest-scoring argument."""
        best = max(turns, key=lambda t: t.overall_score)
        return best.response, best.participant_name

    def format_result(self, result: DebateResult) -> str:
        """Format debate result as markdown."""
        lines = [
            f"# Debate: {result.question}",
            "",
            "## Participants",
        ]
        for p in result.participants:
            lines.append(f"- **{p.name}** — {p.stance} ({p.model})")

        lines += [
            "",
            "## Summary",
            f"- Total speeches: {result.total_turns}",
            f"- Convergence: {'✅ Yes' if result.convergence_reached else '❌ No'} ({result.convergence_score:.2%})",
            f"- Best argument: **{result.best_participant}**",
            "",
            "## Final Synthesis",
            result.synthesized_result,
            "",
            "## Full Transcript",
        ]

        for t in result.turns:
            lines += [
                f"### Speech {t.turn_number}: {t.participant_name} ({t.participant_stance})",
                f"**Overall Score: {t.overall_score}/100**",
                "",
                f"| Criterion | Score |",
                f"|-----------|-------|",
            ]
            for criterion, score in t.scores.items():
                lines.append(f"| {criterion.capitalize()} | {score:.1f} |")
            lines += ["", t.response, "", "---", ""]

        return "\n".join(lines)


# ─── Configuration Helpers ─────────────────────────────────────

def load_config(path: str) -> Dict[str, Any]:
    """Load YAML config file."""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return {}


def build_participants(config: Dict[str, Any], args) -> List[Participant]:
    """Build participant list from config + CLI args."""

    # Determine number of agents
    n_agents = args.agents or config.get("debate", {}).get("default_agents", 3)
    n_agents = max(2, min(8, n_agents))

    # Parse custom models
    models = None
    if args.models:
        models = [m.strip() for m in args.models.split(",")]

    # Parse custom stances
    stances = None
    if args.stances:
        stances = [s.strip() for s in args.stances.split(",")]

    # CLI overrides always take priority. Config is just a fallback.
    has_cli_overrides = bool(models or stances)

    participants = []
    if args.api_mode:
        api_parts = config.get("api_participants", [])
        for i, ap in enumerate(api_parts[:n_agents]):
            participants.append(Participant(
                name=ap.get("name", f"Debater-{i+1}"),
                model=ap.get("model", "gpt-4o"),
                stance=ap.get("stance", DEFAULT_STANCE_ORDER[i % len(DEFAULT_STANCE_ORDER)]),
                personality=ap.get("personality", STANCE_PERSONALITIES.get(
                    ap.get("stance", ""), "Thoughtful and articulate.")),
                provider=ap.get("type", "openai"),
                api_key=ap.get("api_key"),
                speaking_order=i,
            ))
    else:
        # Use config skill_participants only when no CLI overrides
        skill_parts = config.get("skill_participants", [])
        if skill_parts and not has_cli_overrides:
            for i, sp in enumerate(skill_parts[:n_agents]):
                participants.append(Participant(
                    name=sp.get("name", f"Debater-{i+1}"),
                    model=sp.get("model", "sonnet"),
                    stance=sp.get("stance", DEFAULT_STANCE_ORDER[i % len(DEFAULT_STANCE_ORDER)]),
                    personality=sp.get("personality", STANCE_PERSONALITIES.get(
                        sp.get("stance", ""), "Thoughtful and articulate.")),
                    speaking_order=i,
                ))
        else:
            # Fully auto-generated participants (CLI args or smart defaults)
            model_list = models or ["opus", "sonnet", "haiku"]
            stance_list = stances or DEFAULT_STANCE_ORDER

            for i in range(n_agents):
                stance = stance_list[i % len(stance_list)]
                model = model_list[i % len(model_list)]
                name_pool = DEBATER_NAMES.get(stance, [f"Debater-{i+1}"])
                name = name_pool[i % len(name_pool)]

                participants.append(Participant(
                    name=name,
                    model=model,
                    stance=stance,
                    personality=STANCE_PERSONALITIES.get(stance, "Thoughtful and articulate."),
                    speaking_order=i,
                ))

    return participants


# ─── CLI ───────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="🤖 Multi-Model AI Debate System — N-party configurable debate",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python debate_skill.py --question "Is AI a threat to humanity?" --agents 3
  python debate_skill.py --api-mode --question "Should we colonize Mars?" --agents 4
  python debate_skill.py --question "Is remote work better?" --models opus,sonnet,haiku --stances pro,con,neutral
  python debate_skill.py --config config.yaml --question "Your topic" --output result.md
        """
    )
    parser.add_argument("--question", help="Debate question/topic")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    parser.add_argument("--agents", type=int, help="Number of debaters (2-8)")
    parser.add_argument("--turns", type=int, help="Maximum debate rounds")
    parser.add_argument("--models", help="Comma-separated models (opus,sonnet,haiku,fable or gpt-4o,claude-3-opus,...)")
    parser.add_argument("--stances", help="Comma-separated stances (pro,con,neutral,skeptic,...)")
    parser.add_argument("--threshold", type=float, help="Convergence threshold (0-1)")
    parser.add_argument("--api-mode", action="store_true", help="Use external APIs (OpenAI/Anthropic)")
    parser.add_argument("--output", help="Save transcript to file")
    parser.add_argument("--show-config", action="store_true", help="Show configuration and exit")

    args = parser.parse_args()
    config = load_config(args.config)

    if args.show_config:
        print_config(config, args)
        return

    if not args.question:
        # Interactive mode
        print("\n🤖 Multi-Model AI Debate System")
        print("=" * 40)
        args.question = input("Enter debate question: ").strip()
        if not args.question:
            print("No question provided. Exiting.")
            return
        try:
            n = input("Number of debaters [3]: ").strip()
            if n:
                args.agents = int(n)
        except ValueError:
            pass

    # Override config with CLI args
    if args.turns:
        config.setdefault("discussion", {})["max_turns"] = args.turns
    if args.threshold:
        config.setdefault("discussion", {})["convergence_threshold"] = args.threshold

    # Build participants
    participants = build_participants(config, args)
    config.setdefault("discussion", {}).setdefault("max_turns", 6)
    config.setdefault("discussion", {}).setdefault("min_turns_before_convergence", 3)
    config.setdefault("discussion", {}).setdefault("convergence_threshold", 0.85)

    print(f"\nMode: {'API (external models)' if args.api_mode else 'Skill (Claude Agent tools)'}")
    print(f"Participants: {len(participants)} | Max rounds: {config['discussion']['max_turns']}")

    # Run debate
    orchestrator = DebateOrchestrator(participants, config)
    result = orchestrator.run(args.question, api_mode=args.api_mode)

    # Output
    formatted = orchestrator.format_result(result)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(formatted)
        print(f"\n📄 Transcript saved to: {args.output}")
    else:
        print("\n" + formatted)


def print_config(config: Dict[str, Any], args):
    """Print configuration summary."""
    print("\n📋 Configuration Summary")
    print("=" * 40)

    # Skill participants
    sp = config.get("skill_participants", [])
    if sp:
        print(f"\nSkill Mode Participants ({len(sp)}):")
        for p in sp:
            print(f"  - {p.get('name', '?')}: {p.get('model', '?')} / {p.get('stance', '?')}")

    # API participants
    ap = config.get("api_participants", [])
    if ap:
        print(f"\nAPI Mode Participants ({len(ap)}):")
        for p in ap:
            print(f"  - {p.get('name', '?')}: {p.get('model', '?')} ({p.get('type', '?')}) / {p.get('stance', '?')}")

    # Discussion settings
    disc = config.get("discussion", {})
    print(f"\nDiscussion Settings:")
    print(f"  Max turns: {disc.get('max_turns', 6)}")
    print(f"  Threshold: {disc.get('convergence_threshold', 0.85)}")
    print(f"  Min turns: {disc.get('min_turns_before_convergence', 3)}")

    # Evaluation
    ev = config.get("evaluation", {}).get("criteria", {})
    if ev:
        print(f"\nEvaluation Criteria:")
        for name, c in ev.items():
            print(f"  {name}: {c.get('weight', 0)*100:.0f}% — {c.get('description', '')}")


if __name__ == "__main__":
    main()
