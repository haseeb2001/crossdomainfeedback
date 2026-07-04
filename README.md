# Toward Cross-Domain Automated Feedback

This repository contains the code and experimental artifacts for the BEA 2026 paper:

> Toward Cross-Domain Automated Feedback: A Comparative Evaluation of Open-Source Models across Diverse Student Assessment Types

The repository captures experiments in three feedback domains:
- mathematics
- programming
- graduate research writing

The project is organized into separate folders for each feedback domain, with scripts, prompts, sample selection utilities, and output files used to reproduce the experiments described in the paper.

## Repository Structure

- `Math Feedback/`
  - `math_feedback.py`: primary script for generating automated math feedback using prompt-based LLM calls.
  - `final_sample_selected.csv`: selected math examples used in evaluation.
  - `outputs_math/`: generated feedback and evaluation outputs.

- `Programming Feedback/`
  - `run_feedback_generation.py`: main pipeline for programming feedback generation and artifact saving.
  - `sampled_condefects_fixed.json`, `selected_samples.json`: sample data used in experiments.
  - `Updated_prompts/`: prompt templates for programming feedback and analysis.
  - `outputs/`, `python_intermediate/`, `java_intermediate/`: generated submission and feedback artifacts.

- `Writing Feedback/`
  - `exposia_feedback.py`: primary script for generating graduate writing feedback under a 4-dimension rubric.
  - `prompts_writing.py`: writing prompt templates and formatting helpers.
  - `parse_ins_scores.py`: parser for instructor scoring data.
  - `Exposia/`: writing examples and related resources.
  - `outputs_exposia/`: generated writing feedback outputs.

- `requirements.txt`: core Python package requirements for the project.

## Setup

1. Install Python 3.8+.
2. Create and activate a virtual environment.
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Install additional packages used by the scripts if not already present:

```bash
pip install pandas tqdm requests
```

## Usage

Each feedback domain includes a main script that can be executed from the command line. The scripts are designed to use local LLM endpoints (Ollama API) and prompt templates configured in the repository.

Example commands:

```bash
python "Math Feedback/math_feedback.py" --help
python "Programming Feedback/run_feedback_generation.py" --help
python "Writing Feedback/exposia_feedback.py" --help
```

Use the `--help` option to inspect available arguments and configure the paths, models, and output directories for your environment.

## Notes

- The code is designed for research reproduction and evaluation, not for production deployment.
- Local model endpoints are configured in the scripts, such as `OLLAMA_API` and `DEFAULT_OLLAMA_URL`. Update these values as needed for your setup.
- Output artifacts are saved under the respective `outputs*` directories.

## Datasets

The experiments in this repository use three main datasets:
- **Math assessment samples**: selected student math problems and solutions used for automated math feedback generation. The selected examples are available in `Math Feedback/final_sample_selected.csv`.
- **Programming defect dataset**: samples drawn from the open-source ConDefects dataset structure, with Java and Python submissions organized under `Programming Feedback/java_intermediate/` and `Programming Feedback/python_intermediate/`.
- **Writing dataset**: graduate research proposal exposés from the Exposia dataset, loaded via `Writing Feedback/Exposia/` and processed by `Writing Feedback/exposia_feedback.py`.

## Demo

A minimal Hugging Face demo space for the project is available at:

https://huggingface.co/spaces/mhaseeb/Academic_Feedback_Generator

## Citation

Haseeb, Muhammad; Hmue, Min Paing; Imam Amjad, Ahmad; Amjad, Maaz; and Sheng, Victor. 2026. Toward Cross-Domain Automated Feedback: A Comparative Evaluation of Open-Source Models across Diverse Student Assessment Types. In *Proceedings of the 21st Workshop on Innovative Use of NLP for Building Educational Applications (BEA 2026)*, pages 951–963. Association for Computational Linguistics. https://aclanthology.org/2026.bea-1.64/.

### BibTeX

```bibtex
@inproceedings{haseeb-etal-2026-toward,
    title = "Toward Cross-Domain Automated Feedback: A Comparative Evaluation of Open-Source Models across Diverse Student Assessment Types",
    author = "Haseeb, Muhammad  and
      Hmue, Min Paing  and
      Imam Amjad, Ahmad  and
      Amjad, Maaz  and
      Sheng, Victor",
    booktitle = "Proceedings of the 21st Workshop on Innovative Use of {NLP} for Building Educational Applications ({BEA} 2026)",
    month = jul,
    year = "2026",
    address = "San Diego, California, USA",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2026.bea-1.64/",
    doi = "10.18653/v1/2026.bea-1.64",
    pages = "951--963",
    ISBN = "979-8-89176-409-5",
}
```

## Paper Reference

This repository supports the BEA 2026 paper. See the citation above and the ACL Anthology link for details on the methodology, evaluation, and experimental results.

## License

Please add a license file if you intend to publish this repository publicly.
