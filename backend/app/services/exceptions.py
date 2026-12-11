"""Domain errors raised by services and translated to HTTP responses by the routers."""


class ServiceError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(ServiceError):
    pass


class ConflictError(ServiceError):
    pass


class InvalidTransitionError(ServiceError):
    pass


class InvalidFilterError(ServiceError):
    pass


class PermissionDeniedError(ServiceError):
    pass


class AuthenticationError(ServiceError):
    pass
