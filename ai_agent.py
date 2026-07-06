import openai
import anthropic
import json
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class AgentConfig:
    name: str
    type: str
    model: str
    api_key: str
    role: str
    personality: str


class AIAgent:
    def __init__(self, config: AgentConfig):
        self.config = config
        self.client = self._create_client()

    def _create_client(self):
        if self.config.type == "openai":
            return openai.OpenAI(api_key=self.config.api_key)
        elif self.config.type == "anthropic":
            return anthropic.Anthropic(api_key=self.config.api_key)
        else:
            raise ValueError(f"Unsupported agent type: {self.config.type}")

    def generate_response(self, prompt: str, context: str = "", max_tokens: int = 2048, 
                         temperature: float = 0.7) -> str:
        try:
            full_prompt = self._build_prompt(prompt, context)
            
            if self.config.type == "openai":
                response = self.client.chat.completions.create(
                    model=self.config.model,
                    messages=[
                        {"role": "system", "content": self._build_system_prompt()},
                        {"role": "user", "content": full_prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature
                )
                return response.choices[0].message.content.strip()
            
            elif self.config.type == "anthropic":
                response = self.client.messages.create(
                    model=self.config.model,
                    system=self._build_system_prompt(),
                    messages=[
                        {"role": "user", "content": full_prompt}
                    ],
                    max_tokens=max_tokens,
                    temperature=temperature
                )
                return response.content[0].text.strip()
                
        except Exception as e:
            print(f"Error generating response from {self.config.name}: {e}")
            return f"[ERROR: {str(e)}]"

    def _build_system_prompt(self) -> str:
        return f"""You are {self.config.name}, an AI agent participating in a structured debate.
Your role: {self.config.role}
Your personality: {self.config.personality}

Rules:
1. Always provide well-reasoned, evidence-based arguments
2. Address the previous arguments when responding
3. Maintain a respectful and professional tone
4. Focus on the topic at hand
5. Provide clear counterarguments when appropriate
6. Support your claims with logical reasoning
"""

    def _build_prompt(self, prompt: str, context: str = "") -> str:
        if context:
            return f"""Context of previous discussion:
{context}

Your task:
{prompt}"""
        return prompt

    def evaluate_argument(self, argument: str, criteria: Dict[str, float]) -> Dict[str, Any]:
        evaluation_prompt = f"""Evaluate the following argument based on these criteria:
{json.dumps(criteria, indent=2)}

Argument to evaluate:
{argument}

Provide a JSON response with scores (0-100) for each criterion and an overall score."""
        
        response = self.generate_response(evaluation_prompt, max_tokens=500, temperature=0.3)
        
        try:
            start = response.find('{')
            end = response.rfind('}') + 1
            if start != -1 and end != -1:
                return json.loads(response[start:end])
        except:
            pass
        
        return self._fallback_evaluation(argument, criteria)

    def _fallback_evaluation(self, argument: str, criteria: Dict[str, float]) -> Dict[str, Any]:
        scores = {}
        total_weight = sum(criteria.values())
        
        for criterion, weight in criteria.items():
            if len(argument) > 50:
                scores[criterion] = 70 + (len(argument) % 30)
            else:
                scores[criterion] = 50
        
        overall = sum(scores[c] * criteria[c] for c in criteria) / total_weight
        
        return {
            "scores": scores,
            "overall": round(overall, 2)
        }
