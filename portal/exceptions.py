from rpms.exception.exceptions import (
    CandidateNotEligibleError,
    CandidateNotFoundError,
    DuplicateApplicationError,
    JobNotFoundError,
)


class CompanyNotFoundError(Exception):
    pass


class ApplicationNotFoundError(Exception):
    pass


class InvalidStatusTransitionError(Exception):
    pass


class BusinessValidationError(Exception):
    pass


__all__ = [
    'CandidateNotEligibleError',
    'CandidateNotFoundError',
    'DuplicateApplicationError',
    'JobNotFoundError',
    'CompanyNotFoundError',
    'ApplicationNotFoundError',
    'InvalidStatusTransitionError',
    'BusinessValidationError',
]
