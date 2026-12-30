"""Copier Formwork — a Copier template for Rust and Python projects, and its localhost wizard."""

from importlib.metadata import version

from copier_formwork.paths import template_root

__version__ = version("copier-formwork")

__all__ = ["__version__", "template_root"]
