"""Excepciones de dominio compartidas por los servicios."""


class ServiceError(Exception):
    """Error esperado al ejecutar una operación de aplicación."""


class ValidationError(ServiceError, ValueError):
    """Los datos recibidos no cumplen las reglas del sistema."""


class DuplicateMeasurementError(ValidationError):
    """La clave única de una medición ya existe."""


class NotFoundError(ServiceError, LookupError):
    """No existe el registro solicitado."""
