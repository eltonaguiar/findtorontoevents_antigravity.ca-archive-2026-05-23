# Safety Gate Prompt Template
Is this change safe to auto-execute in a repo with 119598+ commits? Be conservative.

Decision: {decision}

Respond ONLY with JSON:
{
  "safe_to_execute": true/false,
  "confidence": 85,
  "reason": "explanation including timeout risk or large-repo impact",
  "recommended_action": "manual|auto|skip"
}