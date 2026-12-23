class BusinessError(Exception):
    """A business failure the API answers with. Each subclass sets its HTTP status and the kebab-case
    error_code sent in the body; the message is the exception's own text, and it reaches the user."""

    status = 400
    error_code = 'business-error'


class CustomerNotFound(BusinessError):
    status = 404
    error_code = 'customer-not-found'


class CustomerCodeTaken(BusinessError):
    status = 409
    error_code = 'customer-code-taken'


class UnitNotFound(BusinessError):
    status = 404
    error_code = 'unit-not-found'


class UnitNotInCustomer(BusinessError):
    """A unit of another customer."""

    status = 422
    error_code = 'unit-not-in-customer'


class CountryNotFound(BusinessError):
    status = 404
    error_code = 'country-not-found'


class StateNotFound(BusinessError):
    status = 422
    error_code = 'state-not-found'


class CityNotFound(BusinessError):
    status = 422
    error_code = 'city-not-found'


class CepNotFound(BusinessError):
    status = 404
    error_code = 'cep-not-found'


class CepUnavailable(BusinessError):
    status = 502
    error_code = 'cep-unavailable'

    def __init__(self):
        super().__init__('the address lookup is unavailable')


class NotAuthenticated(BusinessError):
    status = 401
    error_code = 'not-authenticated'


class UserNotFound(BusinessError):
    status = 404
    error_code = 'user-not-found'


class EmailAlreadyRegistered(BusinessError):
    status = 409
    error_code = 'email-already-registered'


class InvalidCredentials(BusinessError):
    status = 401
    error_code = 'invalid-credentials'


class InvalidPassword(BusinessError):
    """Refused by the password policy (too short)."""

    status = 422
    error_code = 'invalid-password'


class AuthUnavailable(BusinessError):
    status = 502
    error_code = 'auth-unavailable'

    def __init__(self):
        super().__init__('the login service is unavailable')


class DeletionNeedsConfirmation(BusinessError):
    """Deleting a customer takes its units along: it happens only once confirmed. The units tell what would go."""

    status = 409
    error_code = 'deletion-needs-confirmation'

    def __init__(self, units: list[dict]):
        super().__init__('deleting it deletes its units: confirm to go on')
        self.units = units
