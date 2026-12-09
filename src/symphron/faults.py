"""The one error the installation raises when it cannot do what it was asked."""


class InstallFault(Exception):
    """The installation cannot be carried out as asked."""
