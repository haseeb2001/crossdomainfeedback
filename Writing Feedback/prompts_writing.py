"""
Writing Feedback Generation Prompts - Exposia Dataset
======================================================

Framework: 4 Dimensions for Graduate Research Writing Assessment
Based on established academic writing assessment literature:
- Jonsson & Svingby (2007) - rubric validity in education
- Mullins & Kiley (2002) - thesis examination standards
- Denicolo (2003) - PhD assessment criteria

Two approaches:
1. UNIFIED: Single prompt that generates feedback + scores
2. MULTI-AGENT: 4-agent pipeline + Synthesizer

Dimensions (24 criteria, max 33 points):
1. Problem & RQ (MO1-MO7): 7 criteria, max 9
2. Literature & Theory (AP1-AP7, BI1-BI2): 9 criteria, max 12
3. Methodology (AP8, MD1-MD7): 8 criteria, max 8
4. Writing Quality (LA1, LA2): 2 criteria, max 4

Dropped (format-specific, not LLM-evaluable):
- ME1, ME2 (metadata: title, matriculation)
- ST1, ST2 (format: template, page count)
- SC1-SC4 (schedule format)
- AD1, AD2 (subjective bonus/penalty)
"""

# =============================================================================
# SCORING RUBRICS (for reference in prompts)
# =============================================================================
 
CRITERIA_PROBLEM_RQ = """### Problem & Research Question (MO1-MO7)
- MO1 (0-1): Hook - engaging opening that captures attention
- MO2 (0-2): Problem statement
  - 0: problem not mentioned
  - 1: stated generally without details
  - 2: described in detail with all aspects
- MO3 (0-1): Domain - context and scope clearly specified
- MO4 (0-1): Problem relevance - importance communicated
- MO5 (0-1): Current handling - existing approaches and limitations
- MO6 (0-2): Research question
  - 0: no clear research question is explicitly stated
  - 1: a research question is present but is vague, broad, rhetorical, or weakly formulated
  - 2: a clear, precise, and academically formulated research question is explicitly stated
- MO7 (0-1): RQ scope - feasible for Bachelor's thesis
  - 0: scope is too broad, vague, or unrealistic for a Bachelor's thesis
  - 1: scope is clearly defined and realistically manageable within a Bachelor's thesis
"""
 
CRITERIA_LITERATURE = """### Literature & Theory (AP1-AP7, BI1-BI2)
- AP1 (0-1): SOTA present - state of the art discussed and cited
- AP2 (0-2): SOTA relevance - connection to research demonstrated
  - 0: not relevant
  - 1: somewhat relevant
  - 2: clearly relevant and well-connected
- AP3 (0-2): SOTA weaknesses - limitations identified
  - 0: no meaningful critique of prior work is provided
  - 1: critique is present but general, surface-level, or weakly connected to the topic
  - 2: specific and relevant limitations of prior work are clearly identified
- AP4 (0-1): SOTA delimitation - differentiation from own work
- AP5 (0-1): SOTA combination - meaningful synthesis of sources
  - 0: sources are listed or discussed separately without clear synthesis
  - 1: sources are meaningfully combined or compared to support the proposal
- AP6 (0-2): Theoretical framework
  - 0: missing or inappropriate
  - 1: present but unclear structure
  - 2: clear, logical, well-structured
- AP7 (0-1): TF relevance - framework connected to research
- BI1 (0-1): Citation consistency - standardized style
- BI2 (0-2): Literature quality
  - 0: doesn't fit topic
  - 1: fits topic
  - 2: fits and highly relevant"""
 
CRITERIA_METHODOLOGY = """### Methodology (AP8, MD1-MD7)
- AP8 (0-1): Methodology availability - suitable method for RQ exists
- MD1 (0-1): Completeness - methodology addresses all RQs
- MD2 (0-1): Relevance - clear contribution to research project
- MD3 (0-1): Target group - clearly specified and relevant
- MD4 (0-1): Existing material - appropriately references prior work
- MD5 (0-1): Difficulties - potential challenges and solutions
- MD6 (0-1): Possibilities/restrictions - strengths and limitations
- MD7 (0-1): Details - comprehensive implementation explanation"""
 
CRITERIA_WRITING = """### Writing Quality (LA1, LA2)
- LA1 (0-2): Language quality
  - 0: frequent linguistic errors reduce clarity or professionalism
  - 1: minor linguistic issues are present, but the writing is generally clear and understandable
  - 2: the language is clear, consistent, and academically appropriate throughout
- LA2 (0-2): Coherence and structure
  - 0: the structure is unclear, jumpy, or lacks a recognizable thread
  - 1: the overall structure is partly recognizable but uneven or not fully continuous
  - 2: the proposal has a coherent structure and a clear thread from beginning to end"""

# Shared scoring rules
SCORING_RULES = """## Scoring Rules
- Use ONLY integer scores allowed by the rubric (no decimals or fractions)
- Follow the defined ranges strictly (0-1 or 0-2 as specified)"""
 
 
EVALUATION_GUIDANCE = """## Evaluation Guidance
- Score based on how well a criterion is developed, not only on whether it is mentioned.
- Do not award full credit unless the criterion is clearly and sufficiently fulfilled
- Use only information explicitly supported by the text. Do not assume missing details.
- Ensure the scores match the analysis: if your feedback identifies a substantial weakness, the score should reflect that weakness"""

# =============================================================================
# UNIFIED PROMPT
# =============================================================================

UNIFIED_PROMPT = f"""You are an academic writing expert evaluating a Bachelor thesis research proposal (exposé).
 
## Research Proposal
{{expose_text}}
 
## Your Task
1. Score each criterion below according to the rubric
2. Provide constructive feedback to help the student improve
 
## Scoring Criteria (4 Dimensions)
 
{CRITERIA_PROBLEM_RQ}
 
{CRITERIA_LITERATURE}
 
{CRITERIA_METHODOLOGY}
 
{CRITERIA_WRITING}
 
{SCORING_RULES}
 
## Output Format
Provide your response in this exact format:
 
SCORES:
MO1: [score] | MO2: [score] | MO3: [score] | MO4: [score] | MO5: [score] | MO6: [score] | MO7: [score]
AP1: [score] | AP2: [score] | AP3: [score] | AP4: [score] | AP5: [score] | AP6: [score] | AP7: [score]
BI1: [score] | BI2: [score]
AP8: [score] | MD1: [score] | MD2: [score] | MD3: [score] | MD4: [score] | MD5: [score] | MD6: [score] | MD7: [score]
LA1: [score] | LA2: [score]
 
FEEDBACK:
[Your 150-250 word feedback here. Use 3-4 short paragraphs. Start with strengths, then identify key areas for improvement, and provide specific suggestions. Be encouraging but direct. No markdown headers or bullet lists.]
"""

# =============================================================================
# MULTI-AGENT PROMPTS (4 Agents + Synthesizer)
# =============================================================================

# Agent 1: Problem & Research Question
AGENT_PROBLEM_PROMPT = f"""You are an academic writing expert specializing in problem framing and research question formulation.
 
## Research Proposal
{{expose_text}}
 
## Your Task
Score only these criteria and provide brief analysis:
 
{CRITERIA_PROBLEM_RQ}
 
{SCORING_RULES}
 
## Output Format
SCORES:
MO1: [score] | MO2: [score] | MO3: [score] | MO4: [score] | MO5: [score] | MO6: [score] | MO7: [score]
 
ANALYSIS:
[2-3 sentences on problem framing quality. Comment on clarity, relevance, and research question formulation.]
"""

# Agent 2: Literature & Theory
AGENT_LITERATURE_PROMPT = f"""You are an academic writing expert specializing in literature review and theoretical grounding.
 
## Research Proposal
{{expose_text}}
 
## Your Task
Score only these criteria and provide brief analysis:
 
{CRITERIA_LITERATURE}
 
{SCORING_RULES}
 
## Output Format
SCORES:
AP1: [score] | AP2: [score] | AP3: [score] | AP4: [score] | AP5: [score] | AP6: [score] | AP7: [score]
BI1: [score] | BI2: [score]
 
ANALYSIS:
[2-3 sentences on literature review quality. Comment on coverage, synthesis, and theoretical grounding.]
"""

# Agent 3: Methodology
AGENT_METHODOLOGY_PROMPT = f"""You are an academic writing expert specializing in research methodology and study design.
 
## Research Proposal
{{expose_text}}
 
## Your Task
Score only these criteria and provide brief analysis:
 
{CRITERIA_METHODOLOGY}
 
{SCORING_RULES}
 
## Output Format
SCORES:
AP8: [score] | MD1: [score] | MD2: [score] | MD3: [score] | MD4: [score] | MD5: [score] | MD6: [score] | MD7: [score]
 
ANALYSIS:
[2-3 sentences on methodology quality. Comment on completeness, feasibility, and rigor.]
"""

# Agent 4: Writing Quality
AGENT_WRITING_PROMPT = f"""You are an academic writing expert specializing in language quality and structural coherence.
 
## Research Proposal
{{expose_text}}
 
## Your Task
Score only these criteria and provide brief analysis:
 
{CRITERIA_WRITING}
 
{SCORING_RULES}
 
## Output Format
SCORES:
LA1: [score] | LA2: [score]
 
ANALYSIS:
[2-3 sentences on writing quality. Note specific strengths or issues with language, grammar, and structural coherence.]
"""

# Synthesizer: Combines all agent outputs into final feedback
SYNTHESIZER_PROMPT = """You are an academic writing expert. Based on the analyses from multiple specialist reviewers, generate unified feedback for a student's research proposal.
 
## Research Proposal
{expose_text}
 
## Specialist Reviewer Analyses
 
### Problem & Research Question Review
{problem_analysis}
 
### Literature & Theory Review
{literature_analysis}
 
### Methodology Review
{methodology_analysis}
 
### Writing Quality Review
{writing_analysis}
 
## Your Task
Synthesize these analyses into cohesive, helpful feedback for the student.
 
## Guidelines
- 150-250 words maximum (strict)
- Use 3-4 short paragraphs
- Start with key strengths (1-2 sentences)
- Identify most important areas for improvement
- Provide specific, actionable suggestions
- Be encouraging but direct
- No markdown headers, bullets, or formatting
 
## Your Feedback:
"""
 


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def format_unified_prompt(expose_text: str) -> str:
    """Format the unified prompt with the exposé text."""
    return UNIFIED_PROMPT.format(expose_text=expose_text)


def format_agent_problem_prompt(expose_text: str) -> str:
    """Format Agent 1 (Problem & RQ) prompt."""
    return AGENT_PROBLEM_PROMPT.format(expose_text=expose_text)


def format_agent_literature_prompt(expose_text: str) -> str:
    """Format Agent 2 (Literature & Theory) prompt."""
    return AGENT_LITERATURE_PROMPT.format(expose_text=expose_text)


def format_agent_methodology_prompt(expose_text: str) -> str:
    """Format Agent 3 (Methodology) prompt."""
    return AGENT_METHODOLOGY_PROMPT.format(expose_text=expose_text)


def format_agent_writing_prompt(expose_text: str) -> str:
    """Format Agent 4 (Writing Quality) prompt."""
    return AGENT_WRITING_PROMPT.format(expose_text=expose_text)


def format_synthesizer_prompt(
    expose_text: str,
    problem_analysis: str,
    literature_analysis: str,
    methodology_analysis: str,
    writing_analysis: str,
) -> str:
    """Format the synthesizer prompt with all agent analyses."""
    return SYNTHESIZER_PROMPT.format(
        expose_text=expose_text,
        problem_analysis=problem_analysis,
        literature_analysis=literature_analysis,
        methodology_analysis=methodology_analysis,
        writing_analysis=writing_analysis,
    )


def parse_scores(response: str) -> dict:
    """Parse scores from model response."""
    scores = {}
    lines = response.split('\n')
    
    for line in lines:
        if ':' not in line:
            continue
        # Parse lines like "MO1: 1 | MO2: 2"
        parts = line.split('|')
        for part in parts:
            part = part.strip()
            if ':' in part:
                key, value = part.split(':', 1)
                key = key.strip()
                value = value.strip().replace('[', '').replace(']', '')
                try:
                    scores[key] = int(float(value))
                except ValueError:
                    continue
    
    return scores


def aggregate_dimension_scores(criteria_scores: dict) -> dict:
    """Aggregate sub-criteria scores into dimension-level scores."""
    dimensions = {
        'Problem_RQ': ['MO1', 'MO2', 'MO3', 'MO4', 'MO5', 'MO6', 'MO7'],
        'Literature_Theory': ['AP1', 'AP2', 'AP3', 'AP4', 'AP5', 'AP6', 'AP7', 'BI1', 'BI2'],
        'Methodology': ['AP8', 'MD1', 'MD2', 'MD3', 'MD4', 'MD5', 'MD6', 'MD7'],
        'Writing_Quality': ['LA1', 'LA2'],
    }
    
    dimension_scores = {}
    for dimension, criteria in dimensions.items():
        values = [criteria_scores.get(c, 0) for c in criteria if c in criteria_scores]
        if values:
            dimension_scores[dimension] = sum(values)
    
    # Calculate total
    dimension_scores['Total'] = sum(dimension_scores.values())
    
    return dimension_scores


def get_max_scores() -> dict:
    """Return maximum possible scores for each dimension."""
    return {
        'Problem_RQ': 9,
        'Literature_Theory': 13,
        'Methodology': 8,
        'Writing_Quality': 4,
        'Total': 34,
    }


def get_criteria_list() -> list:
    """Return list of all 24 criteria codes."""
    return [
        # Problem & RQ
        'MO1', 'MO2', 'MO3', 'MO4', 'MO5', 'MO6', 'MO7',
        # Literature & Theory
        'AP1', 'AP2', 'AP3', 'AP4', 'AP5', 'AP6', 'AP7', 'BI1', 'BI2',
        # Methodology
        'AP8', 'MD1', 'MD2', 'MD3', 'MD4', 'MD5', 'MD6', 'MD7',
        # Writing Quality
        'LA1', 'LA2',
    ]


# =============================================================================
# EXAMPLE USAGE
# =============================================================================

if __name__ == "__main__":
    example_expose = """
    Title: AI-Driven Code Review Systems
    
    Motivation:
    Software development teams face increasing pressure to deliver high-quality code 
    while maintaining rapid development cycles. Code review is essential but time-consuming.
    
    Research Question:
    How can machine learning improve the efficiency and effectiveness of automated code review?
    
    Approach:
    We will analyze existing code review datasets and develop a transformer-based model
    to detect common code issues and suggest improvements.
    
    Methodology:
    Using the CodeReviewer dataset, we will fine-tune a pre-trained language model
    and evaluate using precision, recall, and developer satisfaction surveys.
    """
    
    print("=" * 60)
    print("4-DIMENSION FRAMEWORK")
    print("=" * 60)
    print("\nDimensions:")
    for dim, max_score in get_max_scores().items():
        print(f"  {dim}: max {max_score}")
    
    print("\n" + "=" * 60)
    print("UNIFIED PROMPT PREVIEW")
    print("=" * 60)
    print(format_unified_prompt(example_expose)[:1500] + "...")
    
    print("\n" + "=" * 60)
    print("AGENT 1: PROBLEM & RQ PROMPT")
    print("=" * 60)
    print(format_agent_problem_prompt(example_expose))