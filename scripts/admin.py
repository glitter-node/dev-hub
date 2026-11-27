import argparse
import getpass
import re
from sqlalchemy import select, or_
from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import User, UserProfile, UserRole, AuditLog, utcnow
from app.core.security import hasher

parser = argparse.ArgumentParser(description="Create an administrator or grant the administrator role")
parser.add_argument("username")
parser.add_argument("email")
args = parser.parse_args()
username = args.username.strip().lower()
email = args.email.strip().lower()
if not re.fullmatch(r"[a-z0-9_]{3,40}", username) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
    raise SystemExit("Enter a valid username and email address")
password = getpass.getpass("Password (leave blank to grant role to existing user): ")
engine = make_engine(get_settings())
try:
    with session_factory(engine).begin() as db:
        user = db.scalar(select(User).where(or_(User.username == username, User.email == email)))
        if user is None:
            if not 12 <= len(password) <= 1024:
                raise SystemExit("New administrator needs a password between 12 and 1024 characters")
            user = User(username=username, email=email, password_hash=hasher.hash(password), status="active", email_verified_at=utcnow())
            db.add(user)
            db.flush()
            db.add(UserProfile(user_id=user.id, display_name=user.username))
            db.add(UserRole(user_id=user.id, role_id=1))
        elif user.username != username or user.email != email:
            raise SystemExit("Username or email already belongs to a different account")
        elif password:
            raise SystemExit("Leave password blank when granting an existing user")
        if not db.get(UserRole, (user.id, 3)):
            db.add(UserRole(user_id=user.id, role_id=3))
            db.add(AuditLog(actor_id=user.id, action="admin.bootstrap", target_type="user", target_id=user.id))
finally:
    engine.dispose()
