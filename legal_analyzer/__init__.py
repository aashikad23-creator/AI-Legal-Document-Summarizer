"""AI Legal Document Summariser & Risk Analyzer."""
from .extract import ExtractionError
from .pipeline import analyze_bytes, analyze_text

__version__ = "1.0.0"
__all__ = ["analyze_bytes", "analyze_text", "ExtractionError", "__version__"]
