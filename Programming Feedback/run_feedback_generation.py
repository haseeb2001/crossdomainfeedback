import os
import gc
import json
import time
import argparse
import requests
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Set
from tqdm import tqdm

from Updated_prompts.prompts_programming import (
    format_unified_prompt,
    format_error_analyzer_prompt,
    format_feedback_generator_prompt,
)

OLLAMA_API = "http://rpg-93-6:52831/api/generate"


# =============================================================================
# HELPERS
# =============================================================================

def safe_read_json(path: Path) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_text(path: Path, content: Optional[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("" if content is None else content)


def write_json(path: Path, data: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def append_jsonl(path: Path, record: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_completed_keys(jsonl_path: Path) -> Set[str]:
    completed = set()
    if not jsonl_path.exists():
        return completed

    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                key = row.get("run_key")
                status = row.get("status")
                if key and status == "success":
                    completed.add(key)
            except json.JSONDecodeError:
                continue
    return completed


def flatten_selected_samples(data: Dict) -> List[Dict]:
    submissions = []
    for lang_group in ["python", "java"]:
        for item in data.get(lang_group, []):
            submissions.append(item)
    return submissions


def build_run_key(submission: Dict, approach: str) -> str:
    return "|".join([
        submission["language"],
        submission["task"],
        submission["submission_id"],
        approach,
    ])


def sanitize_model_name(model: str) -> str:
    return model.replace("/", "_").replace(":", "_")


def get_code_extension(language: str) -> str:
    return "py" if language.lower() == "python" else "java"


def save_submission_artifacts(base_dir: Path, submission: Dict) -> None:
    """
    Save source artifacts once for easier evaluation later.
    """
    ext = get_code_extension(submission["language"])
    write_text(base_dir / "question.txt", submission.get("question"))
    write_text(base_dir / f"faultyVersion.{ext}", submission.get("faulty_code"))
    write_text(base_dir / f"correctVersion.{ext}", submission.get("correct_code"))
    write_text(base_dir / "faultLocation.txt", submission.get("fault_location"))

    metadata = {
        "task": submission["task"],
        "submission_id": submission["submission_id"],
        "language": submission["language"],
        "source_paths": submission.get("paths") or submission.get("source_paths"),
    }
    write_json(base_dir / "submission_metadata.json", metadata)


# =============================================================================
# OLLAMA
# =============================================================================

def call_ollama(
    prompt: str,
    model: str,
    temperature: float = 0.0,
    max_tokens: int = 4096,
    timeout: int = 240,
    keep_alive: str = "5m",
) -> Optional[str]:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "keep_alive": keep_alive,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    try:
        response = requests.post(OLLAMA_API, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json().get("response", "")
        print(f"[DEBUG] Response length: {len(result)}")  # ADD THIS
        if not result:
            print(f"[DEBUG] Empty response! Full JSON: {response.json()}")  # ADD THIS
        return result
    except Exception as e:
        print(f"Ollama API error: {e}")
        return None


def unload_model(model: str, timeout: int = 60) -> None:
    """
    Best-effort unload. Safe if unsupported; failure is ignored.
    """
    payload = {
        "model": model,
        "prompt": "",
        "stream": False,
        "keep_alive": "0s",
    }
    try:
        requests.post(OLLAMA_API, json=payload, timeout=timeout)
    except Exception:
        pass


# =============================================================================
# PROMPT RUNNERS
# =============================================================================

def run_unified(
    submission: Dict,
    model: str,
    timeout: int,
) -> Dict:
    language = submission["language"].lower()
    question = submission.get("question") or "No problem statement available."
    faulty_code = submission["faulty_code"]

    prompt = format_unified_prompt(
        question=question,
        faulty_code=faulty_code,
        language=language,
    )

    feedback = call_ollama(
        prompt=prompt,
        model=model,
        timeout=timeout,
    )

    if feedback is None:
        return {
            "approach": "unified",
            "status": "error",
            "feedback": None,
            "error": "Unified generation failed",
        }

    return {
        "approach": "unified",
        "status": "success",
        "feedback": feedback,
        "error": None,
    }


def run_multi_agent(
    submission: Dict,
    model: str,
    timeout: int,
) -> Dict:
    language = submission["language"].lower()
    question = submission.get("question") or "No problem statement available."
    faulty_code = submission["faulty_code"]

    analyzer_prompt = format_error_analyzer_prompt(
        question=question,
        faulty_code=faulty_code,
        language=language,
    )

    bug_analysis = call_ollama(
        prompt=analyzer_prompt,
        model=model,
        timeout=timeout,
    )

    if bug_analysis is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "bug_analysis": None,
            "feedback": None,
            "error": "Bug analysis failed",
        }

    feedback_prompt = format_feedback_generator_prompt(
        question=question,
        faulty_code=faulty_code,
        error_analysis=bug_analysis,
        language=language,
    )

    feedback = call_ollama(
        prompt=feedback_prompt,
        model=model,
        timeout=timeout,
    )

    if feedback is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "bug_analysis": bug_analysis,
            "feedback": None,
            "error": "Feedback generation failed",
        }

    return {
        "approach": "multi_agent",
        "status": "success",
        "bug_analysis": bug_analysis,
        "feedback": feedback,
        "error": None,
    }


# =============================================================================
# MAIN PROCESSING
# =============================================================================

def get_submission_output_dir(output_root: Path, submission: Dict) -> Path:
    return (
        output_root
        / submission["language"].lower()
        / submission["task"]
        / submission["submission_id"]
    )


def save_approach_outputs(submission_dir: Path, result: Dict) -> None:
    approach = result["approach"]

    if approach == "unified":
        write_text(submission_dir / "unified_feedback.txt", result.get("feedback"))
        write_json(
            submission_dir / "unified_result.json",
            {
                "approach": approach,
                "status": result.get("status"),
                "error": result.get("error"),
            },
        )

    elif approach == "multi_agent":
        write_text(submission_dir / "multi_agent_bug_analysis.txt", result.get("bug_analysis"))
        write_text(submission_dir / "multi_agent_feedback.txt", result.get("feedback"))
        write_json(
            submission_dir / "multi_agent_result.json",
            {
                "approach": approach,
                "status": result.get("status"),
                "error": result.get("error"),
            },
        )


def resolve_approaches(approach_arg: str) -> List[str]:
    if approach_arg == "both":
        return ["unified", "multi_agent"]
    return [approach_arg]

def load_submission_content(submission: Dict) -> Dict:
    paths = submission["paths"]
    content = submission.copy()

    question_path = paths.get("question")
    faulty_path = paths.get("faulty_code")
    correct_path = paths.get("correct_code")
    fault_location_path = paths.get("fault_location")

    if question_path and os.path.exists(question_path):
        with open(question_path, "r", encoding="utf-8") as f:
            content["question"] = f.read()
    else:
        content["question"] = None

    with open(faulty_path, "r", encoding="utf-8") as f:
        content["faulty_code"] = f.read()

    with open(correct_path, "r", encoding="utf-8") as f:
        content["correct_code"] = f.read()

    with open(fault_location_path, "r", encoding="utf-8") as f:
        content["fault_location"] = f.read().strip()

    return content

def main() -> None:
    parser = argparse.ArgumentParser(description="Run programming feedback generation on selected samples")
    parser.add_argument("--input", type=str, required=True, help="Path to selected_samples.json")
    parser.add_argument("--output-dir", type=str, default="./outputs", help="Base output directory")
    parser.add_argument("--model", type=str, default="stewartpark/qwen3.5:27b-bf16", help="Ollama model tag")
    parser.add_argument(
        "--approach",
        type=str,
        default="both",
        choices=["unified", "multi_agent", "both"],
        help="Which approach to run",
    )
    parser.add_argument("--limit", type=int, default=None, help="Run only first N selected samples")
    parser.add_argument("--timeout", type=int, default=900, help="Timeout per Ollama request")
    parser.add_argument("--cleanup-every", type=int, default=5, help="Unload model every N processed submissions")
    parser.add_argument("--sleep-after-cleanup", type=float, default=2.0, help="Sleep time after cleanup")
    parser.add_argument("--resume", action="store_true", help="Resume from existing progress.jsonl")
    args = parser.parse_args()

    selected = safe_read_json(Path(args.input))
    submissions = flatten_selected_samples(selected)

    if args.limit is not None:
        submissions = submissions[: args.limit]

    approaches = resolve_approaches(args.approach)
    model_dir = sanitize_model_name(args.model)
    run_root = Path(args.output_dir) / model_dir
    run_root.mkdir(parents=True, exist_ok=True)

    progress_jsonl = run_root / "progress.jsonl"
    run_metadata_path = run_root / "run_metadata.json"

    completed_keys = load_completed_keys(progress_jsonl) if args.resume else set()

    run_metadata = {
        "input": args.input,
        "model": args.model,
        "approach": args.approach,
        "approaches_resolved": approaches,
        "limit": args.limit,
        "timeout": args.timeout,
        "cleanup_every": args.cleanup_every,
        "sleep_after_cleanup": args.sleep_after_cleanup,
        "resume": args.resume,
        "timestamp": datetime.now().isoformat(),
        "n_selected_submissions": len(submissions),
    }
    write_json(run_metadata_path, run_metadata)

    print(f"Input file: {args.input}")
    print(f"Model: {args.model}")
    print(f"Approaches: {approaches}")
    print(f"Submissions to consider: {len(submissions)}")
    print(f"Resume enabled: {args.resume}")
    print(f"Already completed entries: {len(completed_keys)}")

    processed_submission_counter = 0

    for raw_submission in tqdm(submissions, desc="Submissions"):

        submission = load_submission_content(raw_submission)
        submission_dir = get_submission_output_dir(run_root, submission)
        save_submission_artifacts(submission_dir, submission)

        any_attempted = False

        for approach in approaches:
            run_key = build_run_key(submission, approach)

            if run_key in completed_keys:
                continue

            any_attempted = True
            started_at = datetime.now().isoformat()

            if approach == "unified":
                result = run_unified(
                    submission=submission,
                    model=args.model,
                    timeout=args.timeout,
                )
            else:
                result = run_multi_agent(
                    submission=submission,
                    model=args.model,
                    timeout=args.timeout,
                )

            finished_at = datetime.now().isoformat()
            save_approach_outputs(submission_dir, result)

            progress_record = {
                "run_key": run_key,
                "task": submission["task"],
                "submission_id": submission["submission_id"],
                "language": submission["language"],
                "approach": approach,
                "status": result.get("status"),
                "error": result.get("error"),
                "started_at": started_at,
                "finished_at": finished_at,
                "submission_output_dir": str(submission_dir),
            }
            append_jsonl(progress_jsonl, progress_record)

            if result.get("status") == "success":
                completed_keys.add(run_key)

        if any_attempted:
            processed_submission_counter += 1
            gc.collect()

            if args.cleanup_every > 0 and processed_submission_counter % args.cleanup_every == 0:
                unload_model(args.model)
                gc.collect()
                time.sleep(args.sleep_after_cleanup)

    # Final cleanup
    unload_model(args.model)
    gc.collect()

    print(f"\nDone. Outputs saved under: {run_root}")
    print(f"Progress log: {progress_jsonl}")


if __name__ == "__main__":
    main()