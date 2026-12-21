"""Errors whose messages are safe to display without exposing provider payloads."""


class IncidentError(Exception):
    """Base class for expected application failures."""


class ConfigurationError(IncidentError):
    """Missing or invalid live-provider configuration."""


class InputError(IncidentError):
    """A log or source cannot be analyzed."""


class ProviderError(IncidentError):
    """The provider did not return a usable response."""
