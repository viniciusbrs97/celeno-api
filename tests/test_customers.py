"""The vertical slice: router → me → entity → model, and back in camelCase."""
import pytest

pytestmark = pytest.mark.anyio

SANTA_RITA = {
    'personType': 'company', 'name': 'Agropecuária Santa Rita Ltda', 'tradeName': 'Santa Rita', 'code': 'ERP-0042',
    'email': 'contato@santarita.com.br', 'phone': '66999990000',
    'address': {'zipCode': '78890000', 'street': 'Rodovia BR-163', 'number': 'km 742', 'complement': 'Sede',
                'district': 'Zona Rural', 'city': 'Sorriso', 'state': 'MT'}
}


async def test_a_customer_is_registered_and_read_back_in_camel_case(client):
    created = (await client.post('/customers', json=SANTA_RITA)).json()
    assert created['tradeName'] == 'Santa Rita'
    assert created['address']['zipCode'] == '78890000'

    read = await client.get(f'/customers/{created["id"]}')
    assert read.status_code == 200
    assert read.json() == created


async def test_a_customer_with_no_address_is_accepted(client):
    answer = await client.post('/customers', json={'personType': 'individual', 'name': 'João da Silva'})
    assert answer.status_code == 201
    assert answer.json()['address'] is None


async def test_an_unknown_state_is_refused_by_the_worldwide_context(client):
    body = {**SANTA_RITA, 'address': {**SANTA_RITA['address'], 'state': 'ZZ'}}
    answer = await client.post('/customers', json=body)
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'state-not-found'


async def test_a_city_of_another_state_is_refused(client):
    body = {**SANTA_RITA, 'address': {**SANTA_RITA['address'], 'state': 'SP'}}
    answer = await client.post('/customers', json=body)
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'city-not-found'


async def test_two_customers_do_not_share_a_code(client):
    await client.post('/customers', json=SANTA_RITA)
    answer = await client.post('/customers', json={'personType': 'individual', 'name': 'Outro', 'code': 'erp-0042'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'customer-code-taken'


async def test_a_missing_customer_is_404(client):
    answer = await client.get('/customers/9999')
    assert answer.status_code == 404
    assert answer.json() == {'errorCode': 'customer-not-found', 'message': 'customer 9999 not found'}


async def test_editing_clears_what_is_left_out(client):
    created = (await client.post('/customers', json=SANTA_RITA)).json()
    edited = (await client.put(f'/customers/{created["id"]}',
                               json={'personType': 'company', 'name': 'Santa Rita Ltda'})).json()
    assert edited['tradeName'] is None
    assert edited['address'] is None


async def test_a_unit_belongs_to_its_customer(client):
    customer = (await client.post('/customers', json=SANTA_RITA)).json()
    unit = (await client.post(f'/customers/{customer["id"]}/units',
                              json={'name': 'Unidade Sul', 'city': 'Sorriso', 'state': 'MT'})).json()
    assert unit['customerId'] == customer['id']
    assert (await client.get(f'/customers/{customer["id"]}/units')).json() == [unit]


async def test_deleting_a_customer_with_units_needs_confirmation(client):
    customer = (await client.post('/customers', json=SANTA_RITA)).json()
    await client.post(f'/customers/{customer["id"]}/units', json={'name': 'Unidade Sul'})

    refused = await client.delete(f'/customers/{customer["id"]}')
    assert refused.status_code == 409
    assert refused.json()['errorCode'] == 'deletion-needs-confirmation'
    assert [unit['name'] for unit in refused.json()['units']] == ['Unidade Sul']

    assert (await client.delete(f'/customers/{customer["id"]}?confirmed=true')).status_code == 204
    assert (await client.get(f'/customers/{customer["id"]}')).status_code == 404


async def test_without_a_session_nothing_is_listed(anonymous_client):
    answer = await anonymous_client.get('/customers')
    assert answer.status_code == 401
    assert answer.json()['errorCode'] == 'not-authenticated'
