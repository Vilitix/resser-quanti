"""
pytest configuration for the backend test suite.
Adds backend/src to sys.path so tests can import project modules
without installing the package.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
