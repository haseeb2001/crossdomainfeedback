"""
Programming Feedback Generation Prompts
========================================

Two approaches:
1. UNIFIED: Single prompt that generates feedback directly
2. MULTI-AGENT: 2-stage pipeline (Error Analyzer → Feedback Generator)

Based on:
- Koutcheme et al. (SIGCSE 2025) evaluation criteria
- Self-Debugging (ICLR 2024) for error analysis
- LEDEX (NeurIPS 2024) for pedagogical feedback
"""

# =============================================================================
# UNIFIED PROMPT
# =============================================================================

UNIFIED_PROMPT = """You are a computer science professor teaching an introductory programming course. A student has submitted code that contains bugs.

## Problem Description
{question}

## Student's Code
```{language}
{faulty_code}
```

## Your Task
Provide helpful feedback that:
1. Identifies the bug location and explains what type of error it is
2. Explains the conceptual misunderstanding that led to this bug
3. Describes the fix in plain text (e.g., "change X to Y" or "replace A with B") without providing corrected code

## Guidelines
- Keep response between 150-250 words maximum (strict)
- Use 3-4 short paragraphs (not 1-2 long dense ones)
- No markdown headers, bullet lists, or code blocks
- Start with brief encouragement, then focus on the most critical bug
- Be direct and specific

## Your Feedback:
"""


# =============================================================================
# MULTI-AGENT PROMPTS (2-Stage Pipeline)
# =============================================================================

# Stage 1: Error Analyzer
ERROR_ANALYZER_PROMPT = """You are an expert code analyzer identifying bugs in student code.

## Problem Statement
{question}

## Student's Code
```{language}
{faulty_code}
```

## Task
Identify the primary bug. Output ONLY this format:

BUG LOCATION: <line number or range>
CODE: <the buggy code segment>
ERROR TYPE: <Logic Error | Off-by-One | Incorrect Operator | Wrong Variable | Missing Condition | Other>
ROOT CAUSE: <one sentence technical explanation>
FIX: <one sentence describing the correction>
"""


# Stage 2: Feedback Generator
FEEDBACK_GENERATOR_PROMPT = """You are a computer science professor providing feedback based on a bug analysis.

## Problem Statement
{question}

## Student's Code
```{language}
{faulty_code}
```

## Bug Analysis
{error_analysis}

## Task
Convert this technical analysis into helpful student feedback that:
1. Acknowledges what they did well (1 sentence)
2. Explains the bug location and type
3. Explains the conceptual misunderstanding
4. Describes the fix in plain text (e.g., "change X to Y")

## Guidelines
- 150-250 words maximum (strict)
- Use 3-4 short paragraphs
- No markdown headers, bullets, or code blocks
- Be encouraging but direct

## Your Feedback:
"""


# =============================================================================
# EXAMPLE USAGE
# =============================================================================

def format_unified_prompt(question, faulty_code, language="python"):
    """Format the unified prompt with problem details."""
    return UNIFIED_PROMPT.format(
        question=question,
        faulty_code=faulty_code,
        language=language
    )


def format_error_analyzer_prompt(question, faulty_code, language="python"):
    """Format the error analyzer prompt."""
    return ERROR_ANALYZER_PROMPT.format(
        question=question,
        faulty_code=faulty_code,
        language=language
    )


def format_feedback_generator_prompt(question, faulty_code, error_analysis, language="python"):
    """Format the feedback generator prompt."""
    return FEEDBACK_GENERATOR_PROMPT.format(
        question=question,
        faulty_code=faulty_code,
        error_analysis=error_analysis,
        language=language
    )


# =============================================================================
# EVALUATION CRITERIA (for reference)
# =============================================================================

EVALUATION_CRITERIA = """
## Programming Feedback Evaluation Criteria
(Based on Koutcheme et al., SIGCSE 2025)

### M1: Identification Accuracy (EA)
- Does the feedback correctly identify the actual error(s) in the code?
- Scale: 1 (Incorrect) - 5 (Perfectly accurate)

### M2: Identification Selectivity (ES)
- Does the feedback avoid mentioning non-existent errors?
- Scale: 1 (Many false positives) - 5 (No false positives)

### M3: Identification Clarity (EC)
- Is the error identification clear and understandable?
- Scale: 1 (Confusing) - 5 (Crystal clear)

### M4: Guidance Accuracy (FA)
- Does the feedback guide toward the correct solution?
- Scale: 1 (Misleading) - 5 (Perfectly guiding)

### M5: Guidance Selectivity (FS)
- Does the feedback avoid unnecessary or irrelevant suggestions?
- Scale: 1 (Much irrelevant content) - 5 (All relevant)

### M6: Guidance Clarity (FC)
- Is the guidance clear and actionable?
- Scale: 1 (Confusing) - 5 (Crystal clear)
"""


if __name__ == "__main__":
    # Example usage
    example_question = """
    Given an integer N, find the minimum number of operations to reduce N to 1.
    Operations allowed: If N is even, divide by 2. If N is odd, subtract 1.
    """
    
    example_faulty_code = """
def min_operations(n):
    count = 0
    while n > 1:
        if n % 2 == 0:
            n = n / 2  # Bug: should use integer division //
        else:
            n = n - 1
        count += 1
    return count
    """
    
    print("=" * 60)
    print("UNIFIED PROMPT EXAMPLE")
    print("=" * 60)
    print(format_unified_prompt(example_question, example_faulty_code))
    
    print("\n" + "=" * 60)
    print("MULTI-AGENT: ERROR ANALYZER PROMPT")
    print("=" * 60)
    print(format_error_analyzer_prompt(example_question, example_faulty_code))
    
    print("\n" + "=" * 60)
    print("MULTI-AGENT: FEEDBACK GENERATOR PROMPT")
    print("=" * 60)
    example_analysis = """
{
    "bug_location": {
        "line_number": 5,
        "code_segment": "n = n / 2"
    },
    "error_type": "Type Error",
    "severity": "Critical",
    "root_cause": "Using regular division (/) instead of integer division (//) causes n to become a float",
    "student_misconception": "Student may not understand the difference between / and // in Python, or didn't consider that the loop condition and modulo operation expect integers",
    "expected_behavior": "n should remain an integer after division",
    "actual_behavior": "n becomes a float (e.g., 2.5), causing incorrect behavior in subsequent iterations"
}
    """
    print(format_feedback_generator_prompt(example_question, example_faulty_code, example_analysis))