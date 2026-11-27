import argparse
import getpass
from sqlalchemy import select
from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import User, UserProfile, UserRole, AuditLog, utcnow
from app.core.security import hasher

parser = argparse.ArgumentParser(description="Create an administrator or grant the administrator role")
parser.add_argument("username")
parser.add_argument("email")
args = parser.parse_args()
password = getpass.getpass("Password (leave blank to grant role to existing user): ")
engine = make_engine(get_settings())
try:
    with session_factory(engine).begin() as db:
        user = db.scalar(select(User).where(User.username == args.username.lower(), User.email == args.email.lower()))
        if user is None:
            if len(password) < 12:
                raise SystemExit("New administrator needs a password of at least 12 characters")
            user = User(username=args.username.lower(), email=args.email.lower(), password_hash=hasher.hash(password), status="active", email_verified_at=utcnow())
            db.add(user)
            db.flush()
            db.add(UserProfile(user_id=user.id, display_name=user.username))
            db.add(UserRole(user_id=user.id, role_id=1))
        elif password:
            raise SystemExit("Leave password blank when granting an existing user")
        if not db.get(UserRole, (user.id, 3)):
            db.add(UserRole(user_id=user.id, role_id=3))
            db.add(AuditLog(actor_id=user.id, action="admin.bootstrap", target_type="user", target_id=user.id))
finally:
    engine.dispose()
