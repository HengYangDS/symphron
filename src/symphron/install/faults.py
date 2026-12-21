"""The one error the installation raises when it cannot do what it was asked."""


class InstallFault(Exception):
    """The installation cannot be carried out as asked."""

    def __init__(self, message="", *, impact=None):
        super().__init__(message)
        self.impact = impact
