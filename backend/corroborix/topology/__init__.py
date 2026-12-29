"""Dependency graph built from evidence, and multi-hop downstream impact."""

from .graph import DependencyGraph
from .identity import declared, naming, relation, same_component, spelled, unite

__all__ = ["DependencyGraph", "declared", "naming", "relation", "same_component", "spelled", "unite"]
