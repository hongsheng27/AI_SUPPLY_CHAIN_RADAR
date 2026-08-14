from typing import Any

from backend.app.ai.providers.base import LLMProvider


class MockProvider(LLMProvider):
    last_usage = None

    def generate_tool_input(
        self,
        *,
        prompt: str,
        tool: dict[str, Any],
        tool_name: str,
        cache_prefix: str | None = None,
    ) -> dict[str, Any]:
        if tool_name == "map_thesis_impact":
            return {
                "impact": "support",
                "impact_weight": "high",
                "reason": (
                    "The signal directly describes continued advanced packaging "
                    "capacity expansion, which supports the assumption that TSMC "
                    "continues expanding that capacity."
                ),
                "confidence_level": "high",
            }

        if tool_name == "answer_with_citations":
            return {
                "answer": (
                    "The retrieved sources indicate that TSMC continued expanding "
                    "advanced packaging capacity, including CoWoS, and continued "
                    "investing in advanced packaging facilities in Taiwan. [S1] [S2]"
                ),
                "citations": [
                    {
                        "citation_id": "S1",
                        "source_document_id": 3,
                        "chunk_id": 6,
                        "excerpt": "continued to expand advanced packaging capacity, including CoWoS",
                    },
                    {
                        "citation_id": "S2",
                        "source_document_id": 2,
                        "chunk_id": 5,
                        "excerpt": "continue to invest in leading edge and advanced packaging facilities",
                    },
                ],
                "confidence": "medium",
                "missing_information": [
                    "The current retrieved sources do not quantify the exact CoWoS capacity increase."
                ],
            }

        return {
            "signals": [
                {
                    "company": "TSMC",
                    "supply_chain_node": "CoWoS / Advanced Packaging",
                    "signal_type": "capacity_expansion",
                    "sentiment": "positive",
                    "summary": "TSMC will continue investing in leading edge and advanced packaging facilities in Taiwan over the next several years.",
                    "confidence_level": "high",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "high",
                    "time_horizon": "long_term",
                    "evidence_text": "We will continue to invest in leading edge and advanced packaging facilities in Taiwan over the next several years across several locations",
                },
                {
                    "company": "TSMC",
                    "supply_chain_node": "Advanced Node",
                    "signal_type": "capex_increase",
                    "sentiment": "positive",
                    "summary": "TSMC plans continued investment in leading edge facilities, indicating sustained advanced-node capital intensity.",
                    "confidence_level": "medium",
                    "evidence_level": "primary",
                    "evidence_directness": "direct",
                    "salience": "medium",
                    "time_horizon": "long_term",
                    "evidence_text": "We will continue to invest in leading edge and advanced packaging facilities in Taiwan over the next several years across several locations",
                },
            ]
        }
