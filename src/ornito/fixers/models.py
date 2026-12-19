"""Pydantic models for framework-specific zero-hallucination GEO & schema fixers."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FrameworkTarget = Literal["nextjs", "shopify", "wordpress", "ikas", "astro", "remix"]


class PatchFile(BaseModel):
    """Single ready-to-apply patch file for a target framework repository or store."""

    path: str
    language: str
    description: str
    content: str


class FrameworkFixBundle(BaseModel):
    """Multi-file zero-hallucination fix bundle tailored to a target platform."""

    framework: FrameworkTarget
    domain: str
    brand_name: str
    url: str
    score_before: int
    findings_addressed: list[str] = Field(default_factory=list)
    files: list[PatchFile] = Field(default_factory=list)
    install_steps: list[str] = Field(default_factory=list)
    pr_title: str
    pr_body: str
    zero_hallucination_guarantee: bool = True
