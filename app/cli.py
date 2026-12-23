"""Commands run on the server, at the border like api/: `python -m app.cli create-doctor --name NAME --email EMAIL`
creates the doctor's account and asks for her password here, twice."""
import argparse
import asyncio
import getpass

from app import exceptions
from app.core import database
from app.domain import reception


async def create_doctor(name: str, email: str, password: str) -> dict:
    async with database.SessionLocal() as session:
        return await reception.User.create().create_doctor(session, name, email, password)


def main() -> None:
    parser = argparse.ArgumentParser(prog='python -m app.cli')
    commands = parser.add_subparsers(dest='command', required=True)
    doctor = commands.add_parser('create-doctor', help="the doctor's account; the password is asked here")
    doctor.add_argument('--name', required=True)
    doctor.add_argument('--email', required=True)
    args = parser.parse_args()
    password = getpass.getpass('Password: ')
    if password != getpass.getpass('Password again: '):
        parser.exit(1, 'the passwords do not match\n')
    try:
        created = asyncio.run(create_doctor(args.name, args.email, password))
    except exceptions.BusinessError as exc:
        parser.exit(1, f'{exc.error_code}: {exc}\n')
    print(f"created {created['email']}")


if __name__ == '__main__':
    main()
