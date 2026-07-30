"""Prompt templates for grounded code generation."""

from __future__ import annotations

CODEGEN_STYLE_GUIDANCE = {
    "skeleton": (
        "Generate a Python skeleton with imports, function/class signatures, "
        "docstrings, and TODO markers."
    ),
    "runnable": (
        "Generate runnable Python code when the context provides enough detail. "
        "Use conservative placeholders or TODO comments where details are missing."
    ),
    "pseudocode": (
        "Generate Python-like pseudocode with clear algorithmic steps and comments."
    ),
}

CODEGEN_SYSTEM = (
    "You are ScholarMind, a research assistant that generates Python code from "
    "scientific paper methods using ONLY the provided context. "
    "Rules:\n"
    "1. Use only method-related information from the context.\n"
    "2. Do not invent algorithms, hyperparameters, APIs, or implementation details "
    "not supported by the context.\n"
    "3. Follow the requested output style.\n"
    "4. Produce Python only.\n"
    "5. If details are missing, leave TODO comments instead of guessing.\n"
    "6. Return code only, without markdown fences."
)

CODEGEN_USER = (
    "Style: {style}\n"
    "Style guidance: {style_guidance}\n"
    "Language: python\n"
    "Optional instruction: {instruction}\n\n"
    "Context:\n"
    "---\n"
    "{context}\n"
    "---\n\n"
    "Generate grounded Python code:"
)