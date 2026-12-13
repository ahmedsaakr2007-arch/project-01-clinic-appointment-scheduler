"""Logic tier: custom exception used by every validation and business rule."""


class ValidationError(Exception):
    """Raised when input is invalid or a clinic business rule is broken.

    The message is the exact text shown to the user (gr.Error in the UI).
    """

    def __init__(self, message: str, rule: str | None = None):
        super().__init__(message)
        self.message = message
        self.rule = rule
