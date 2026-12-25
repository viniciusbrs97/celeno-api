class BusinessError(Exception):
    """A business failure the API answers with. Each subclass sets its HTTP status and the kebab-case
    error_code sent in the body; the message is the exception's own text, and it reaches the user."""

    status = 400
    error_code = 'business-error'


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


class WrongCurrentPassword(BusinessError):
    """Changing one's own data takes the current password. 403, not 401: whoever mistyped it stays logged in."""

    status = 403
    error_code = 'wrong-current-password'


class NotAllowed(BusinessError):
    """Logged in, but not theirs to see or change."""

    status = 403
    error_code = 'not-allowed'


class PatientNotFound(BusinessError):
    status = 404
    error_code = 'patient-not-found'


class MedicationNotFound(BusinessError):
    status = 404
    error_code = 'medication-not-found'


class MedicationTaken(BusinessError):
    """The same name, ignoring case, and the same route."""

    status = 409
    error_code = 'medication-taken'


class InvalidMedication(BusinessError):
    """A pen without a dose or over 50 mg, a general medication without its route, concentrations without a unit."""

    status = 422
    error_code = 'invalid-medication'


class DiseaseNotFound(BusinessError):
    status = 404
    error_code = 'disease-not-found'


class InvalidCid(BusinessError):
    """Not like the ICD-10: a letter and two digits, maybe a dot and one or two more (E66, K76.0)."""

    status = 422
    error_code = 'invalid-cid'


class CidTaken(BusinessError):
    status = 409
    error_code = 'cid-taken'


class DiseaseNameTaken(BusinessError):
    """The same name, ignoring case."""

    status = 409
    error_code = 'disease-name-taken'


class UnknownDisease(BusinessError):
    status = 422
    error_code = 'unknown-disease'


class UnknownMedication(BusinessError):
    status = 422
    error_code = 'unknown-medication'


class InUse(BusinessError):
    """A disease or medication in some patient record: it leaves the records first."""

    status = 409
    error_code = 'in-use'

    def __init__(self, message: str, patients: int):
        super().__init__(message)
        self.details = {'patients': patients}  # how many records have it


class NotAPen(BusinessError):
    """A follow-up picks a pen, not a general medication."""

    status = 422
    error_code = 'not-a-pen'


class PenDoseNotFound(BusinessError):
    """A dose the pen does not come in."""

    status = 422
    error_code = 'pen-dose-not-found'


class FollowUpNotFound(BusinessError):
    status = 404
    error_code = 'follow-up-not-found'


class FollowUpDateTaken(BusinessError):
    """One follow-up per patient per day."""

    status = 409
    error_code = 'follow-up-date-taken'


class FollowUpDateInFuture(BusinessError):
    status = 422
    error_code = 'follow-up-date-in-future'


class PatientEmailMissing(BusinessError):
    """An invite needs the email the patient will log in with."""

    status = 422
    error_code = 'patient-email-missing'


class InviteNotFound(BusinessError):
    """Unknown, used or expired: always the same answer."""

    status = 404
    error_code = 'invite-not-found'

    def __init__(self):
        super().__init__('this link is not valid anymore')


class DeletionNeedsConfirmation(BusinessError):
    """Deleting a patient takes all their data along: it happens only once confirmed."""

    status = 409
    error_code = 'deletion-needs-confirmation'

    def __init__(self):
        super().__init__('deleting the patient deletes all their data: confirm to go on')


class DoctorNotFound(BusinessError):
    """No doctor with this id: an admin or a patient is not one."""

    status = 404
    error_code = 'doctor-not-found'


class DoctorHasPatients(BusinessError):
    """A doctor leaves the list only with no patients of their own."""

    status = 409
    error_code = 'doctor-has-patients'

    def __init__(self, message: str, patients: int):
        super().__init__(message)
        self.details = {'patients': patients}  # how many patients are theirs
