"""
Exposia Writing Feedback Generation Script
==========================================

4-Dimension Framework for Graduate Research Writing Assessment:
1. Problem & RQ (MO1-MO7)
2. Literature & Theory (AP1-AP7, BI1-BI2)
3. Methodology (AP8, MD1-MD7)
4. Writing Quality (LA1, LA2)

Two approaches:
- Unified: Single prompt generates scores + feedback
- Multi-Agent: 4 agents + synthesizer

Outputs: 24 sub-criteria scores + dimension scores + feedback (150-250 words)
"""

import os
import gc
import json
import time
import argparse
import requests
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple
from tqdm import tqdm
from parse_ins_scores import parse_instructor_scores, format_scores_string


from prompts_writing import (
    format_unified_prompt,
    format_agent_problem_prompt,
    format_agent_literature_prompt,
    format_agent_methodology_prompt,
    format_agent_writing_prompt,
    format_synthesizer_prompt,
    parse_scores,
    aggregate_dimension_scores,
    get_max_scores,
    get_criteria_list,
)


OLLAMA_API = "http://rpg-93-1:59070/api/generate"


# =============================================================================
# HELPERS
# =============================================================================

def safe_read_json(path: Path) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text_file(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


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


def sanitize_model_name(model: str) -> str:
    return model.replace("/", "_").replace(":", "_")


def extract_latex_content(latex_text: str) -> str:
    """
    Extract main content from LaTeX document.
    Removes preamble and focuses on document body.
    """
    # Try to extract content between \begin{document} and \end{document}
    match = re.search(r'\\begin\{document\}(.*?)\\end\{document\}', latex_text, re.DOTALL)
    if match:
        content = match.group(1)
    else:
        content = latex_text
    
    # Remove common LaTeX commands that don't add content value
    content = re.sub(r'\\maketitle', '', content)
    content = re.sub(r'\\printbibliography', '', content)
    content = re.sub(r'\\newif.*?\\fi', '', content, flags=re.DOTALL)
    
    # Clean up multiple newlines
    content = re.sub(r'\n{3,}', '\n\n', content)
    
    return content.strip()


def extract_feedback_from_response(response: str) -> str:
    """Extract just the feedback portion from model response."""
    # Look for FEEDBACK: marker
    if "FEEDBACK:" in response:
        parts = response.split("FEEDBACK:", 1)
        if len(parts) > 1:
            return parts[1].strip()
    
    # If no marker, return everything after SCORES section
    if "SCORES:" in response:
        lines = response.split('\n')
        in_scores = False
        feedback_lines = []
        for line in lines:
            if "SCORES:" in line:
                in_scores = True
                continue
            if in_scores and line.strip() and not any(c in line for c in [':', '|']):
                # Likely start of feedback
                feedback_lines.append(line)
            elif feedback_lines:
                feedback_lines.append(line)
        return '\n'.join(feedback_lines).strip()
    
    return response.strip()


# =============================================================================
# OLLAMA
# =============================================================================

def call_ollama(
    prompt: str,
    model: str,
    temperature: float = 0.0,
    max_tokens: int = 4096,
    timeout: int = 300,
    keep_alive: str = "5m",
    think: bool = False,
) -> Optional[str]:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": keep_alive,
        "think": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    try:
        response = requests.post(OLLAMA_API, json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json().get("response", "")
    except Exception as e:
        print(f"Ollama API error: {e}")
        return None


def unload_model(model: str, timeout: int = 60) -> None:
    """Best-effort unload."""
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
    expose_text: str,
    model: str,
    timeout: int,
    think: bool = False,
) -> Dict:
    prompt = format_unified_prompt(expose_text=expose_text)

    response = call_ollama(
        prompt=prompt,
        model=model,
        timeout=timeout,
        think=think,
    )

    if response is None:
        return {
            "approach": "unified",
            "status": "error",
            "raw_response": None,
            "scores": {},
            "dimension_scores": {},
            "feedback": None,
            "error": "Unified generation failed",
        }

    # Parse scores and feedback
    scores = parse_scores(response)
    dimension_scores = aggregate_dimension_scores(scores)
    feedback = extract_feedback_from_response(response)

    return {
        "approach": "unified",
        "status": "success",
        "raw_response": response,
        "scores": scores,
        "dimension_scores": dimension_scores,
        "feedback": feedback,
        "error": None,
    }


def run_multi_agent(
    expose_text: str,
    model: str,
    timeout: int,
    think: bool = False,
) -> Dict:
    """Run 4-agent + synthesizer pipeline."""
    
    all_scores = {}
    agent_analyses = {}
    
    # Agent 1: Problem & RQ
    problem_prompt = format_agent_problem_prompt(expose_text)
    problem_response = call_ollama(problem_prompt, model, timeout=timeout, think=think)
    
    if problem_response is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "error": "Problem agent failed",
            "agent_responses": {},
            "scores": {},
            "dimension_scores": {},
            "feedback": None,
        }
    
    agent_analyses["problem"] = problem_response
    all_scores.update(parse_scores(problem_response))
    
    # Agent 2: Literature & Theory
    lit_prompt = format_agent_literature_prompt(expose_text)
    lit_response = call_ollama(lit_prompt, model, timeout=timeout, think=think)
    
    if lit_response is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "error": "Literature agent failed",
            "agent_responses": agent_analyses,
            "scores": all_scores,
            "dimension_scores": {},
            "feedback": None,
        }
    
    agent_analyses["literature"] = lit_response
    all_scores.update(parse_scores(lit_response))
    
    # Agent 3: Methodology
    method_prompt = format_agent_methodology_prompt(expose_text)
    method_response = call_ollama(method_prompt, model, timeout=timeout, think=think)
    
    if method_response is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "error": "Methodology agent failed",
            "agent_responses": agent_analyses,
            "scores": all_scores,
            "dimension_scores": {},
            "feedback": None,
        }
    
    agent_analyses["methodology"] = method_response
    all_scores.update(parse_scores(method_response))
    
    # Agent 4: Writing Quality
    writing_prompt = format_agent_writing_prompt(expose_text)
    writing_response = call_ollama(writing_prompt, model, timeout=timeout, think=think)
    
    if writing_response is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "error": "Writing agent failed",
            "agent_responses": agent_analyses,
            "scores": all_scores,
            "dimension_scores": {},
            "feedback": None,
        }
    
    agent_analyses["writing"] = writing_response
    all_scores.update(parse_scores(writing_response))
    
    # Synthesizer: Combine all analyses
    synth_prompt = format_synthesizer_prompt(
        expose_text=expose_text,
        problem_analysis=problem_response,
        literature_analysis=lit_response,
        methodology_analysis=method_response,
        writing_analysis=writing_response,
    )
    
    synth_response = call_ollama(synth_prompt, model, timeout=timeout, think=think)
    
    if synth_response is None:
        return {
            "approach": "multi_agent",
            "status": "error",
            "error": "Synthesizer failed",
            "agent_responses": agent_analyses,
            "scores": all_scores,
            "dimension_scores": aggregate_dimension_scores(all_scores),
            "feedback": None,
        }
    
    agent_analyses["synthesizer"] = synth_response
    dimension_scores = aggregate_dimension_scores(all_scores)
    
    return {
        "approach": "multi_agent",
        "status": "success",
        "agent_responses": agent_analyses,
        "scores": all_scores,
        "dimension_scores": dimension_scores,
        "feedback": synth_response,
        "error": None,
    }


# =============================================================================
# DATA LOADING
# =============================================================================

def load_exposia_dataset(data_dir: Path) -> List[Dict]:
    """
    Load Exposia dataset.
    Expects structure:
        data_dir/
            expose_001/
                expose.tex
                scores.json (instructor scores)
            expose_002/
                ...
    """
    samples = []
    
    if not data_dir.exists():
        print(f"Warning: Data directory {data_dir} does not exist")
        return samples
    
    for expose_dir in sorted(data_dir.iterdir()):
        if not expose_dir.is_dir():
            continue
        
        # Find the .tex file
        draft_expose_dir = expose_dir / "draft"
        tex_files = list(draft_expose_dir.glob("*.tex"))
        if not tex_files:
            continue
        
        tex_file = tex_files[0]
        latex_content = read_text_file(tex_file)
        
        # Try to load instructor scores if available
        scores_file = expose_dir / "scores.json"
        if scores_file.exists():
            instructor_scores = parse_instructor_scores(scores_file)
        
        samples.append({
            "id": expose_dir.name,
            "path": str(tex_file),
            "latex_content": latex_content,
            "expose_text": extract_latex_content(latex_content),
            "instructor_scores": instructor_scores,
        })
    
    return samples


def load_from_json(json_path: Path) -> List[Dict]:
    """Load samples from a JSON file."""
    data = safe_read_json(json_path)
    
    # Handle different JSON formats
    if isinstance(data, list):
        return data
    elif isinstance(data, dict) and "samples" in data:
        return data["samples"]
    else:
        raise ValueError(f"Unexpected JSON format in {json_path}")


# =============================================================================
# OUTPUT HANDLING
# =============================================================================

def get_sample_output_dir(output_root: Path, sample: Dict) -> Path:
    return output_root / sample["id"]


def save_sample_artifacts(sample_dir: Path, sample: Dict) -> None:
    """Save source artifacts for evaluation."""
    write_text(sample_dir / "expose.tex", sample.get("latex_content"))
    write_text(sample_dir / "expose_text.txt", sample.get("expose_text"))
    
    if sample.get("instructor_scores"):
        write_json(sample_dir / "instructor_scores.json", sample["instructor_scores"])
    
    metadata = {
        "id": sample["id"],
        "source_path": sample.get("path"),
        "framework": {
            "dimensions": ["Problem_RQ", "Literature_Theory", "Methodology", "Writing_Quality"],
            "n_criteria": 24,
            "max_total": 33,
        },
    }
    write_json(sample_dir / "sample_metadata.json", metadata)


def save_approach_outputs(sample_dir: Path, result: Dict) -> None:
    approach = result["approach"]
    
    if approach == "unified":
        write_text(sample_dir / "unified_feedback.txt", result.get("feedback"))
        write_text(sample_dir / "unified_raw_response.txt", result.get("raw_response"))
        write_json(sample_dir / "unified_scores.json", {
            "criteria_scores": result.get("scores", {}),
            "dimension_scores": result.get("dimension_scores", {}),
            "max_scores": get_max_scores(),
        })
        write_json(sample_dir / "unified_result.json", {
            "approach": approach,
            "status": result.get("status"),
            "error": result.get("error"),
        })
    
    elif approach == "multi_agent":
        write_text(sample_dir / "multi_agent_feedback.txt", result.get("feedback"))
        write_json(sample_dir / "multi_agent_scores.json", {
            "criteria_scores": result.get("scores", {}),
            "dimension_scores": result.get("dimension_scores", {}),
            "max_scores": get_max_scores(),
        })
        write_json(sample_dir / "multi_agent_result.json", {
            "approach": approach,
            "status": result.get("status"),
            "error": result.get("error"),
        })
        
        # Save individual agent responses
        agent_dir = sample_dir / "agent_responses"
        agent_dir.mkdir(parents=True, exist_ok=True)
        for agent_name, response in result.get("agent_responses", {}).items():
            write_text(agent_dir / f"{agent_name}.txt", response)


def resolve_approaches(approach_arg: str) -> List[str]:
    if approach_arg == "both":
        return ["unified", "multi_agent"]
    return [approach_arg]


def build_run_key(sample: Dict, approach: str) -> str:
    return f"{sample['id']}|{approach}"


# =============================================================================
# MAIN
# =============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run writing feedback generation on Exposia dataset (4-dimension framework)"
    )
    parser.add_argument("--input", type=str, required=True, 
                        help="Path to data directory or JSON file with samples")
    parser.add_argument("--output-dir", type=str, default="./outputs_exposia", 
                        help="Base output directory")
    parser.add_argument("--model", type=str, default="qwen3.5:27b-bf16", 
                        help="Ollama model tag")
    parser.add_argument("--approach", type=str, default="both",
                        choices=["unified", "multi_agent", "both"],
                        help="Which approach to run")
    parser.add_argument("--limit", type=int, default=None, 
                        help="Run only first N samples")
    parser.add_argument("--timeout", type=int, default=300, 
                        help="Timeout per Ollama request")
    parser.add_argument("--cleanup-every", type=int, default=3, 
                        help="Unload model every N samples")
    parser.add_argument("--sleep-after-cleanup", type=float, default=2.0, 
                        help="Sleep time after cleanup")
    parser.add_argument("--resume", action="store_true", 
                        help="Resume from existing progress.jsonl")
    parser.add_argument("--ollama-url", type=str, default=None,
                        help="Override Ollama API URL")
    parser.add_argument("--thinking", action="store_true",
                        help="Enable thinking/reasoning mode")
    args = parser.parse_args()
    
    # Override Ollama URL if provided
    global OLLAMA_API
    if args.ollama_url:
        OLLAMA_API = args.ollama_url
    
    # Print framework info
    print("=" * 60)
    print("4-Dimension Writing Assessment Framework")
    print("=" * 60)
    print("Dimensions:")
    for dim, max_score in get_max_scores().items():
        print(f"  {dim}: max {max_score}")
    print(f"Total criteria: {len(get_criteria_list())}")
    print("=" * 60)
    
    # Load samples
    input_path = Path(args.input)
    if input_path.is_dir():
        samples = load_exposia_dataset(input_path)
    elif input_path.suffix == ".json":
        samples = load_from_json(input_path)
    else:
        raise ValueError(f"Input must be a directory or JSON file: {input_path}")
    
    if args.limit is not None:
        samples = samples[:args.limit]
    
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
        "resume": args.resume,
        "thinking": args.thinking,
        "timestamp": datetime.now().isoformat(),
        "n_samples": len(samples),
        "framework": {
            "dimensions": ["Problem_RQ", "Literature_Theory", "Methodology", "Writing_Quality"],
            "n_criteria": 24,
            "max_total": 33,
        },
    }
    write_json(run_metadata_path, run_metadata)
    
    print(f"\nInput: {args.input}")
    print(f"Model: {args.model}")
    print(f"Approaches: {approaches}")
    print(f"Samples: {len(samples)}")
    print(f"Resume: {args.resume}")
    print(f"Completed: {len(completed_keys)}")
    print(f"Thinking mode: {args.thinking}")
    
    processed_counter = 0
    
    for sample in tqdm(samples, desc="Samples"):
        sample_dir = get_sample_output_dir(run_root, sample)
        save_sample_artifacts(sample_dir, sample)
        
        any_attempted = False
        
        for approach in approaches:
            run_key = build_run_key(sample, approach)
            
            if run_key in completed_keys:
                continue
            
            any_attempted = True
            started_at = datetime.now().isoformat()
            
            expose_text = sample.get("expose_text", "")
            
            if approach == "unified":
                result = run_unified(
                    expose_text=expose_text,
                    model=args.model,
                    timeout=args.timeout,
                    think=args.thinking,
                )
            else:
                result = run_multi_agent(
                    expose_text=expose_text,
                    model=args.model,
                    timeout=args.timeout,
                    think=args.thinking,
                )
            
            finished_at = datetime.now().isoformat()
            save_approach_outputs(sample_dir, result)
            
            progress_record = {
                "run_key": run_key,
                "sample_id": sample["id"],
                "approach": approach,
                "status": result.get("status"),
                "error": result.get("error"),
                "n_scores_parsed": len(result.get("scores", {})),
                "started_at": started_at,
                "finished_at": finished_at,
                "output_dir": str(sample_dir),
            }
            append_jsonl(progress_jsonl, progress_record)
            
            if result.get("status") == "success":
                completed_keys.add(run_key)
        
        if any_attempted:
            processed_counter += 1
            gc.collect()
            
            if args.cleanup_every > 0 and processed_counter % args.cleanup_every == 0:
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