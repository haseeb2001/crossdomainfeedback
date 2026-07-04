import argparse
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import requests
from tqdm import tqdm


# =============================================================================
# OLLAMA
# =============================================================================

# DEFAULT_OLLAMA_URL = "http://rpg-93-1:60201/api/generate"
DEFAULT_OLLAMA_URL = "http://rpg-93-6:45514/api/generate"


def call_ollama(
    prompt: str,
    model: str,
    ollama_url: str,
    temperature: float = 0.0,
    max_tokens: int = 2048,
    timeout: int = 240,
    keep_alive: str = "5m",
    thinking: bool = False,
) -> Optional[str]:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,  # thinking is not needed for feedback generation
        "keep_alive": keep_alive,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    try:
        response = requests.post(ollama_url, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json().get("response", "")
        return result if result else None
    except Exception as e:
        print(f"Ollama API error: {e}")
        return None


# =============================================================================
# PROMPTS
# =============================================================================

UNIFIED_PROMPT = """You are a mathematics tutor providing feedback on a student's incorrect solution.

## Problem
{problem}

## Student Answer
{student_answer}

## Student Process
{student_process}

## Your Task
Provide feedback to help the student understand and correct their mistake.

## Guidelines
- Identify the most important mathematical error or misunderstanding.
- Do not mark correct steps as incorrect.
- Base your feedback only on the problem, student answer, and student process.
- Do not assume missing reasoning unless clearly implied.
- Keep the explanation mathematically clear and appropriate for the student's level.
- Focus on the student's actual mistake.
- Provide step-by-step guidance that helps the student move toward the correct solution.

## Output Format
FEEDBACK:
[Write 50-120 words. Briefly acknowledge what the student did correctly if appropriate, explain the main mistake, and guide the student toward correction while mentioning the correct answer.]
"""

AGENT_ERROR_ANALYZER_PROMPT = """You are a mathematics tutor analyzing a student's incorrect solution.

## Problem
{problem}

## Student Answer
{student_answer}

## Student Process
{student_process}

## Your Task
Identify the student's main mathematical error.

## Guidelines
- Use only the information in the problem, student answer, and student process.
- Do not mark correct steps as incorrect.
- Focus on the single most important error that explains why the student is wrong.
- If the process is incomplete or unclear, say so rather than inventing missing reasoning.
- Keep your diagnosis concise and mathematically precise.

## Output Format
ERROR LOCATION:
[State the step or part of the student's work where the main error appears, or say "unclear"]

ERROR TYPE:
[conceptual / procedural / computational / unclear]

CONCEPTUAL GAP:
[State the likely misunderstanding in 1-2 sentences, or say "none identified"]

ERROR DIAGNOSIS:
[Write 2-4 sentences explaining the main mistake.]
"""

AGENT_FEEDBACK_GENERATOR_PROMPT = """You are a mathematics tutor providing feedback to a student.

## Problem
{problem}

## Student Answer
{student_answer}

## Student Process
{student_process}

## Error Analysis
{error_analysis}

## Your Task
Write feedback that helps the student understand and correct the mistake.

## Guidelines
- Keep the feedback mathematically accurate.
- Focus on the diagnosed error.
- Do not introduce unrelated concepts.
- Do not mark correct steps as incorrect.
- Make the explanation clear and suitable for the student's level.
- Provide scaffolded, step-by-step guidance where helpful.
- The student should be able to use your feedback to revise their work.

## Output Format
FEEDBACK:
[Write 50-120 words. Briefly acknowledge what the student did correctly if appropriate, explain the mistake clearly, and guide the student toward the correct reasoning while mentioning the correct answer.]
"""


def format_unified_prompt(row: Dict) -> str:
    return UNIFIED_PROMPT.format(
        problem=row.get("Problem", ""),
        student_answer=row.get("student_answer", ""),
        student_process=row.get("student_process", ""),
    )


def format_error_analyzer_prompt(row: Dict) -> str:
    return AGENT_ERROR_ANALYZER_PROMPT.format(
        problem=row.get("Problem", ""),
        student_answer=row.get("student_answer", ""),
        student_process=row.get("student_process", ""),
    )


def format_feedback_generator_prompt(row: Dict, error_analysis: str) -> str:
    return AGENT_FEEDBACK_GENERATOR_PROMPT.format(
        problem=row.get("Problem", ""),
        student_answer=row.get("student_answer", ""),
        student_process=row.get("student_process", ""),
        error_analysis=error_analysis,
    )


# =============================================================================
# HELPERS
# =============================================================================

def safe_text(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def row_to_record(row: pd.Series) -> Dict:
    return {
        "id": safe_text(row.get("id")),
        "student_id": safe_text(row.get("student_id")),
        "category": safe_text(row.get("category")),
        "associated_concepts": row.get("associated_concepts", []),
        "Problem": safe_text(row.get("Problem")),
        "student_answer": safe_text(row.get("student_answer")),
        "student_process": safe_text(row.get("student_process")),
        "teacher_review": safe_text(row.get("teacher_review")),
        "correct_answer": safe_text(row.get("correct")),
        "options":safe_text(row.get("options")),
    }


def clean_feedback(text: Optional[str]) -> str:
    if not text:
        return ""
    text = text.strip()

    # Remove leading FEEDBACK header if present
    text = re.sub(r"^\s*FEEDBACK:\s*", "", text, flags=re.IGNORECASE)
    return text.strip()


def load_completed_ids(output_path: Path) -> set:
    if not output_path.exists():
        return set()

    completed = set()
    try:
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            for item in data:
                completed.add(str(item.get("id")))
    except Exception:
        pass
    return completed


def save_results(results: List[Dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


# =============================================================================
# GENERATION
# =============================================================================

def generate_unified_feedback(
    record: Dict,
    model: str,
    ollama_url: str,
    timeout: int,
    thinking: bool,
) -> Dict:
    prompt = format_unified_prompt(record)
    raw_response = call_ollama(
        prompt=prompt,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        thinking=thinking,
    )

    feedback = clean_feedback(raw_response)

    return {
        "approach": "unified",
        # "prompt": prompt,
        # "raw_response": raw_response,
        "feedback": feedback,
    }


def generate_multi_agent_feedback(
    record: Dict,
    model: str,
    ollama_url: str,
    timeout: int,
    thinking: bool,
) -> Dict:
    error_prompt = format_error_analyzer_prompt(record)
    error_response = call_ollama(
        prompt=error_prompt,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        thinking=thinking,
    )

    error_analysis = error_response or ""

    feedback_prompt = format_feedback_generator_prompt(record, error_analysis)
    feedback_response = call_ollama(
        prompt=feedback_prompt,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        thinking=thinking,
    )

    feedback = clean_feedback(feedback_response)

    return {
        "approach": "multi_agent",
        # "error_analyzer_prompt": error_prompt,
        "error_analyzer_raw_response": error_response,
        # "feedback_generator_prompt": feedback_prompt,
        # "feedback_generator_raw_response": feedback_response,
        "feedback": feedback,
    }


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Generate mathematics feedback using unified or multi-agent prompting.")
    parser.add_argument("--input", required=True, help="Path to CSV/JSON/Parquet file containing selected math samples.")
    parser.add_argument("--output-dir", default="./outputs_math", help="Directory to save results.")
    parser.add_argument("--model", required=True, help="Ollama model name.")
    parser.add_argument("--approach", choices=["unified", "multi_agent", "both"], default="both")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit on number of samples.")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL)
    parser.add_argument("--thinking", action="store_true", help="Enable model thinking if supported.")
    parser.add_argument("--sleep", type=float, default=0.0, help="Sleep seconds between samples.")

    args = parser.parse_args()

    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if input_path.suffix.lower() == ".csv":
        df = pd.read_csv(input_path)
    elif input_path.suffix.lower() == ".json":
        df = pd.read_json(input_path)
    elif input_path.suffix.lower() == ".parquet":
        df = pd.read_parquet(input_path)
    else:
        raise ValueError(f"Unsupported input file type: {input_path.suffix}")

    if args.limit is not None:
        df = df.head(args.limit)

    approaches = ["unified", "multi_agent"] if args.approach == "both" else [args.approach]

    print(f"Input file: {input_path}")
    print(f"Model: {args.model}")
    print(f"Approaches: {approaches}")
    print(f"Samples to consider: {len(df)}")
    print(f"Resume enabled: {args.resume}")

    for approach in approaches:
        output_path = output_dir / f"math_feedback_{approach}_{args.model.replace(':', '_')}.json"

        existing_results: List[Dict] = []
        completed_ids = set()

        if args.resume and output_path.exists():
            with open(output_path, "r", encoding="utf-8") as f:
                existing_results = json.load(f)
            completed_ids = {str(item.get("id")) for item in existing_results}

        print(f"\n=== Running approach: {approach} ===")
        print(f"Already completed entries: {len(completed_ids)}")

        results = list(existing_results)

        for _, row in tqdm(df.iterrows(), total=len(df), desc=f"{approach}"):
            record = row_to_record(row)
            sample_id = str(record["id"])

            if args.resume and sample_id in completed_ids:
                continue

            if approach == "unified":
                generation = generate_unified_feedback(
                    record=record,
                    model=args.model,
                    ollama_url=args.ollama_url,
                    timeout=args.timeout,
                    thinking=args.thinking,
                )
            else:
                generation = generate_multi_agent_feedback(
                    record=record,
                    model=args.model,
                    ollama_url=args.ollama_url,
                    timeout=args.timeout,
                    thinking=args.thinking,
                )

            result_item = {
                "id": record["id"],
                "student_id": record["student_id"],
                "category": record["category"],
                "associated_concepts": record["associated_concepts"],
                "problem": record["Problem"],
                "student_answer": record["student_answer"],
                "student_process": record["student_process"],
                "teacher_review": record["teacher_review"],
                "correct_answer": record["correct_answer"],
                "options": record["options"],
                # "model": args.model,
                # "thinking": args.thinking,
                **generation,
            }

            results.append(result_item)
            save_results(results, output_path)

            if args.sleep > 0:
                time.sleep(args.sleep)

        print(f"Saved: {output_path}")


if __name__ == "__main__":
    main()