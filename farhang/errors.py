"""Safe exception hierarchy for Farhang."""


class FarhangError(Exception):
    """Base class for typed, user-text-free failures."""


class PrivacyError(FarhangError):
    """Privacy processing failed."""


class PackError(FarhangError):
    """A language pack could not be loaded or selected."""


class ConfigError(FarhangError):
    """Configuration is missing or invalid."""


class ContractError(FarhangError):
    """A pipeline stage violated a data-contract invariant."""


class LeakageError(FarhangError):
    """Data split or benchmark leakage was detected."""


class HomographError(FarhangError):
    """A homograph correction requires explicit confirmation."""


class ModelError(FarhangError):
    """A model could not be loaded or used."""
