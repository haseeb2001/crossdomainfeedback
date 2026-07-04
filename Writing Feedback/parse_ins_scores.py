import json
from pathlib import Path
from typing import Dict, Optional


# =============================================================================
# MAPPING: scores.json criteria → Our rubric codes
# =============================================================================

CRITERIA_MAPPING = {
    # Problem & Research Question (MO1-MO7)
    "Hook existing": "MO1",
    "Anker": "MO2",              # "Anker" = Problem statement (anchor)
    "Domain": "MO3",
    "Problem relevance": "MO4",
    "Problem handling": "MO5",
    "Teaser (RQ)": "MO6",
    "RQ Limitation": "MO7",
    
    # Literature & Theory (AP1-AP7, BI1-BI2)
    "SOTA": "AP1",
    "SOTA Relevance": "AP2",
    "SOTA Weaknesses": "AP3",
    "SOTA Delimitation": "AP4",
    "SOTA Combination": "AP5",
    "Theoretical Framework": "AP6",
    "Relevance of theoretical framework": "AP7",
    "Bibliography Consistency": "BI1",
    "Key literature": "BI2",
    
    # Methodology (AP8, MD1-MD7)
    "Methodology Availability": "AP8",
    "Methodology Completeness": "MD1",
    "Methodology Relevance": "MD2",
    "Methodology Target group": "MD3",
    "Methodology Existing Material": "MD4",
    "Methodology Difficulties": "MD5",
    "Methodology Possibilities/restrictions": "MD6",
    "Methodology Details": "MD7",
    
    # Writing Quality (LA1, LA2)
    "Language quality": "LA1",
    "Common Thread": "LA2",
}

# Criteria we're NOT using (excluded from our 26-criterion framework)
EXCLUDED_CRITERIA = [
    "Template used",           # Format-specific
    "Number of pages",         # Format-specific
    "Preliminary title",       # Metadata
    "Metadata available",      # Metadata
    "Schedule Availability",   # Schedule section (excluded)
    "Schedule Completeness",   # Schedule section (excluded)
    "Schedule Block Description",  # Schedule section (excluded)
    "Schedule Realistic Relevance",  # Schedule section (excluded)
    "Additional points",       # Grading adjustment
    "Negative points",         # Grading adjustment
    "Additional infos",        # Notes
]


def parse_instructor_scores(scores_json_path: Path) -> Optional[Dict]:
    """
    Parse scores.json and extract expert draft scores in our format.
    
    Args:
        scores_json_path: Path to scores.json
        
    Returns:
        Dict with scores in our format, or None if not found
        
    Output format:
        {
            "MO1": 1, "MO2": 2, "MO3": 1, ...
            "AP1": 1, "AP2": 2, ...
            "BI1": 0, "BI2": 1,
            "MD1": 1, ...
            "LA1": 0, "LA2": 1,
            "_metadata": {
                "author": "...",
                "grader": "...",
                "total": 34
            }
        }
    """
    if not scores_json_path.exists():
        return None
    
    try:
        with open(scores_json_path, 'r', encoding='utf-8') as f:
            all_scores = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error reading {scores_json_path}: {e}")
        return None
    
    # Filter for type='draft' and role='expert'
    expert_draft = None
    for entry in all_scores:
        if entry.get("type") == "draft" and entry.get("role") == "expert":
            expert_draft = entry
            break
    
    if expert_draft is None:
        return None
    
    # Convert criteria to our format
    criteria = expert_draft.get("criteria", {})
    converted_scores = {}
    
    for original_name, our_code in CRITERIA_MAPPING.items():
        if original_name in criteria:
            converted_scores[our_code] = criteria[original_name]
        else:
            converted_scores[our_code] = None  # Missing
    
    total_achieved = 0
    for k, v in converted_scores.items():
        if k.startswith("_"):
            continue
        if v is not None:
            total_achieved += v

    # Add metadata
    converted_scores["_metadata"] = {
        "author": expert_draft.get("author", ""),
        "grader": expert_draft.get("grader", ""),
        "group": expert_draft.get("group", ""),
        "total_max": 34,  # Based on our rubric
        "total_achieved": total_achieved
    }
    
    return converted_scores


def format_scores_string(scores: Dict) -> str:
    """
    Format scores dict into our standard output string format.
    
    Returns:
        String like:
        MO1: 1 | MO2: 2 | MO3: 1 | MO4: 1 | MO5: 1 | MO6: 2 | MO7: 1
        AP1: 1 | AP2: 2 | AP3: 2 | AP4: 1 | AP5: 1 | AP6: 1 | AP7: 1
        BI1: 0 | BI2: 1
        AP8: 1 | MD1: 1 | MD2: 1 | MD3: 1 | MD4: 1 | MD5: 1 | MD6: 1 | MD7: 1
        LA1: 0 | LA2: 1
    """
    if not scores:
        return ""
    
    lines = []
    
    # Problem & RQ
    mo_scores = " | ".join([f"{k}: {scores.get(k, '?')}" for k in 
                           ["MO1", "MO2", "MO3", "MO4", "MO5", "MO6", "MO7"]])
    lines.append(mo_scores)
    
    # Literature (AP1-AP7)
    ap_scores = " | ".join([f"{k}: {scores.get(k, '?')}" for k in 
                           ["AP1", "AP2", "AP3", "AP4", "AP5", "AP6", "AP7"]])
    lines.append(ap_scores)
    
    # Bibliography
    bi_scores = " | ".join([f"{k}: {scores.get(k, '?')}" for k in ["BI1", "BI2"]])
    lines.append(bi_scores)
    
    # Methodology
    md_scores = " | ".join([f"{k}: {scores.get(k, '?')}" for k in 
                           ["AP8", "MD1", "MD2", "MD3", "MD4", "MD5", "MD6", "MD7"]])
    lines.append(md_scores)
    
    # Writing
    la_scores = " | ".join([f"{k}: {scores.get(k, '?')}" for k in ["LA1", "LA2"]])
    lines.append(la_scores)
    
    return "\n".join(lines)


def calculate_dimension_totals(scores: Dict) -> Dict:
    """
    Calculate totals per dimension.
    
    Returns:
        {
            "problem_rq": {"score": X, "max": 9},
            "literature": {"score": X, "max": 12},
            "methodology": {"score": X, "max": 8},
            "writing": {"score": X, "max": 4},
            "total": {"score": X, "max": 33}
        }
    """
    def safe_sum(keys):
        return sum(scores.get(k, 0) or 0 for k in keys)
    
    problem_rq = safe_sum(["MO1", "MO2", "MO3", "MO4", "MO5", "MO6", "MO7"])
    literature = safe_sum(["AP1", "AP2", "AP3", "AP4", "AP5", "AP6", "AP7", "BI1", "BI2"])
    methodology = safe_sum(["AP8", "MD1", "MD2", "MD3", "MD4", "MD5", "MD6", "MD7"])
    writing = safe_sum(["LA1", "LA2"])
    
    return {
        "problem_rq": {"score": problem_rq, "max": 9},
        "literature": {"score": literature, "max": 12},
        "methodology": {"score": methodology, "max": 8},
        "writing": {"score": writing, "max": 4},
        "total": {"score": problem_rq + literature + methodology + writing, "max": 33}
    }

