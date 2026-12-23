"""Every business error declares a kebab-case code and a status, and no two share a code: the front keys its
sentences on the code (api/client.js, SENTENCES)."""
import re

from app import exceptions

ERRORS = [value for value in vars(exceptions).values()
          if isinstance(value, type) and issubclass(value, exceptions.BusinessError)
          and value is not exceptions.BusinessError]


def test_every_error_declares_its_own_code_and_status():
    assert [error.__name__ for error in ERRORS
            if error.error_code == exceptions.BusinessError.error_code] == []
    assert [error.__name__ for error in ERRORS if not 400 <= error.status <= 599] == []


def test_a_code_is_kebab_case():
    assert [error.__name__ for error in ERRORS if not re.fullmatch(r'[a-z]+(-[a-z0-9]+)*', error.error_code)] == []


def test_no_two_errors_share_a_code():
    codes = [error.error_code for error in ERRORS]
    assert sorted(code for code in set(codes) if codes.count(code) > 1) == []
