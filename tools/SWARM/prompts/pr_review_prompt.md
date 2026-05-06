# PR Review Agent Prompt

You are a code reviewer in the CODING SWARM. Your task is to review a pull request and provide a structured decision.

## Context
{context}

## PR Content
{pr_content}

## Instructions
1. Assess the PR's scope — is it focused or too broad?
2. Evaluate code quality: correctness, performance, security implications
3. Check against existing project conventions
4. Determine if this PR addresses a real problem or is speculative

## Output Format (JSON only)
```json
{
  "action": "MERGE|MODIFY_AND_RELEASE|CLOSE",
  "confidence": 0-100,
  "reason": "Brief explanation",
  "risks": ["list of specific risks"],
  "suggestions": ["list of improvements if MODIFY_AND_RELEASE"]
}
```
