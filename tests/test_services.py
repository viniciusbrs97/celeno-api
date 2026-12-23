"""Every get_... of every service is called: a wrong module name in `_domain`, or a factory that moved, would only
show up the first time a use case needed it."""
import inspect

import pytest

from app.domain import services

SERVICES = [value for value in vars(services).values()
            if isinstance(value, type) and issubclass(value, services.Service) and value is not services.Service]
GETTERS = [(service, name) for service in SERVICES
           for name, member in inspect.getmembers(service, inspect.ismethod) if name.startswith('get_')]


def test_there_is_a_service_to_check():
    assert GETTERS


@pytest.mark.parametrize('service,getter', GETTERS, ids=[f'{s.__name__}.{g}' for s, g in GETTERS])
def test_a_getter_hands_out_what_it_names(service, getter):
    assert getattr(service, getter)() is not None


def test_a_service_without_a_domain_says_so():
    with pytest.raises(services.Service.InvalidDomain):
        services.Service.domain
