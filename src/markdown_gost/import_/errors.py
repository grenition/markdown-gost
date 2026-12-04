"""Import pipeline errors."""


class PandocError(RuntimeError):
    """The DOCX-to-Markdown conversion failed."""


class ImportLimitError(PandocError):
    """The document exceeds an import resource limit."""
