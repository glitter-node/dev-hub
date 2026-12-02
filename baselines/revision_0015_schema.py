from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    profile: Mapped["UserProfile"] = relationship(back_populates="user", uselist=False)

class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100))
    bio: Mapped[str] = mapped_column(Text, default="")
    avatar: Mapped[str | None] = mapped_column(String(500))
    website_url: Mapped[str | None] = mapped_column(String(500))
    locale: Mapped[str] = mapped_column(String(10), default="ko")
    theme: Mapped[str] = mapped_column(String(10), default="system")
    terms_version: Mapped[str | None] = mapped_column(String(40))
    privacy_version: Mapped[str | None] = mapped_column(String(40))
    consented_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    theme_hue: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user: Mapped[User] = relationship(back_populates="profile")

class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)

class Permission(Base):
    __tablename__ = "permissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)

class UserRole(Base):
    __tablename__ = "user_roles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), primary_key=True)

class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id"), primary_key=True)

class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (Index("ix_sessions_user_active", "user_id", "revoked_at", "expires_at"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)

class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"
    __table_args__ = (Index("ix_email_verify_expiry", "expires_at", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    __table_args__ = (Index("ix_password_reset_expiry", "expires_at", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)

class EmailChangeToken(Base):
    __tablename__ = "email_change_tokens"
    __table_args__ = (Index("ix_email_change_expiry", "expires_at", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    new_email: Mapped[str] = mapped_column(String(254))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    details: Mapped[str | None] = mapped_column(String(500))

class RateLimit(Base):
    __tablename__ = "rate_limits"
    __table_args__ = (Index("ix_rate_limits_window_key", "window_start", "key_hash"),)
    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime)
    count: Mapped[int] = mapped_column(Integer)

class DeveloperProfile(Base):
    __tablename__ = "developer_profiles"
    __table_args__ = (Index("ix_developer_profiles_visibility_updated", "visibility", "updated_at", "user_id"), Index("ix_developers_public_moderation_date", "visibility", "moderation_restricted", "updated_at", "user_id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    headline: Mapped[str] = mapped_column(String(160), default="")
    location: Mapped[str] = mapped_column(String(120), default="")
    company: Mapped[str] = mapped_column(String(120), default="")
    visibility: Mapped[str] = mapped_column(String(10), default="private")
    avatar_media_id: Mapped[int | None] = mapped_column(ForeignKey("media_assets.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    moderation_restricted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    avatar_media: Mapped["MediaAsset | None"] = relationship(foreign_keys=[avatar_media_id])

class DeveloperLink(Base):
    __tablename__ = "developer_links"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("developer_profiles.user_id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    url: Mapped[str] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

class Technology(Base):
    __tablename__ = "technologies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text, default="")
    website_url: Mapped[str | None] = mapped_column(String(500))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    icon: Mapped[str | None] = mapped_column(String(40))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

class DeveloperTechnology(Base):
    __tablename__ = "developer_technologies"
    __table_args__ = (Index("ix_developer_technologies_technology_id", "technology_id"),)
    user_id: Mapped[int] = mapped_column(ForeignKey("developer_profiles.user_id"), primary_key=True)
    technology_id: Mapped[int] = mapped_column(ForeignKey("technologies.id"), primary_key=True)

class MediaAsset(Base):
    __tablename__ = "media_assets"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    storage_key: Mapped[str] = mapped_column(String(80), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    input_mime: Mapped[str] = mapped_column(String(40))
    encoded_mime: Mapped[str] = mapped_column(String(40), default="image/webp")
    file_size: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("owner_id", "slug", name="uq_projects_owner_slug"),
        Index("ix_projects_visibility_published", "visibility", "published_at", "id"),
        Index("ix_projects_public_moderation_date", "visibility", "moderation_restricted", "published_at", "id"),
        Index("ix_projects_owner_updated", "owner_id", "updated_at", "id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(100))
    summary: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True, index=True)
    cover_media_id: Mapped[int | None] = mapped_column(ForeignKey("media_assets.id"), nullable=True)
    repository_url: Mapped[str | None] = mapped_column(String(500))
    website_url: Mapped[str | None] = mapped_column(String(500))
    demo_url: Mapped[str | None] = mapped_column(String(500))
    documentation_url: Mapped[str | None] = mapped_column(String(500))
    license_name: Mapped[str] = mapped_column(String(100), default="")
    development_status: Mapped[str] = mapped_column(String(20), default="development")
    visibility: Mapped[str] = mapped_column(String(10), default="private")
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    discussions_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", deferred=True)
    project_comments_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", deferred=True)
    release_comments_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1", deferred=True)
    personal_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_project_personal_owner"), nullable=True, index=True)
    moderation_restricted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    category: Mapped[Category | None] = relationship()
    cover_media: Mapped[MediaAsset | None] = relationship(foreign_keys=[cover_media_id])
    releases: Mapped[list["Release"]] = relationship(back_populates="project")

class ProjectTechnology(Base):
    __tablename__ = "project_technologies"
    __table_args__ = (Index("ix_project_technologies_technology_id", "technology_id"),)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    technology_id: Mapped[int] = mapped_column(ForeignKey("technologies.id"), primary_key=True)

class ProjectImage(Base):
    __tablename__ = "project_images"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    media_id: Mapped[int] = mapped_column(ForeignKey("media_assets.id"), unique=True)
    alt_text: Mapped[str] = mapped_column(String(200), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    media: Mapped[MediaAsset] = relationship()

class DeveloperFollow(Base):
    __tablename__ = "developer_follows"
    __table_args__ = (
        UniqueConstraint("follower_id", "following_id", name="uq_developer_follows_pair"),
        CheckConstraint("follower_id <> following_id", name="ck_developer_follows_not_self"),
        Index("ix_developer_follows_following", "following_id", "created_at"),
        Index("ix_developer_follows_follower", "follower_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    following_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class ProjectLike(Base):
    __tablename__ = "project_likes"
    __table_args__ = (UniqueConstraint("user_id", "project_id", name="uq_project_likes_pair"), Index("ix_project_likes_project", "project_id"), Index("ix_project_likes_user", "user_id", "created_at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class ProjectBookmark(Base):
    __tablename__ = "project_bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "project_id", name="uq_project_bookmarks_pair"), Index("ix_project_bookmarks_project", "project_id"), Index("ix_project_bookmarks_user", "user_id", "created_at"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class SocialActivity(Base):
    __tablename__ = "social_activities"
    __table_args__ = (
        UniqueConstraint("release_id", name="uq_social_activities_release_id"),
        Index("ix_social_activities_actor_created", "actor_id", "created_at", "id"),
        Index("ix_social_activities_project_created", "project_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    event_type: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    release_id: Mapped[int | None] = mapped_column(ForeignKey("releases.id", name="fk_social_activities_release_id"))

class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (UniqueConstraint("project_id", "version", name="uq_releases_project_version"), Index("ix_releases_project_status", "project_id", "status", "published_at", "id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    version: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    release_type: Mapped[str] = mapped_column(String(20))
    visibility: Mapped[str] = mapped_column(String(10), default="public")
    downloads: Mapped[int] = mapped_column(BigInteger, default=0)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    restriction_reason: Mapped[str | None] = mapped_column(String(500))
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    project: Mapped[Project] = relationship(back_populates="releases")
    assets: Mapped[list["ReleaseAsset"]] = relationship(back_populates="release")
    changelog: Mapped[list["ReleaseChangelog"]] = relationship(back_populates="release")

class ReleaseAsset(Base):
    __tablename__ = "release_assets"
    __table_args__ = (Index("ix_release_assets_release_order", "release_id", "sort_order", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    display_name: Mapped[str] = mapped_column(String(160))
    original_name: Mapped[str | None] = mapped_column(String(255))
    storage_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    external_url: Mapped[str | None] = mapped_column(String(1000))
    media_type: Mapped[str | None] = mapped_column(String(100))
    file_size: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(500), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    downloads: Mapped[int] = mapped_column(BigInteger, default=0)
    clicks: Mapped[int] = mapped_column(BigInteger, default=0)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    restriction_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    release: Mapped[Release] = relationship(back_populates="assets")

class ReleaseChangelog(Base):
    __tablename__ = "release_changelog"
    __table_args__ = (Index("ix_release_changelog_release_order", "release_id", "sort_order", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id"), index=True)
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(1000))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    release: Mapped[Release] = relationship(back_populates="changelog")

class ReleaseFileCleanup(Base):
    __tablename__ = "release_file_cleanup"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    storage_key: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class ProjectDiscussion(Base):
    __tablename__ = "project_discussions"
    __table_args__ = (Index("ix_discussions_project_activity", "project_id", "last_activity_at", "id"), Index("ix_discussions_project_category_activity", "project_id", "category", "last_activity_at", "id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    moderation_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_previous_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

class DiscussionReply(Base):
    __tablename__ = "discussion_replies"
    __table_args__ = (Index("ix_discussion_replies_thread", "discussion_id", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    discussion_id: Mapped[int] = mapped_column(ForeignKey("project_discussions.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("discussion_replies.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    moderation_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_previous_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

class ProjectComment(Base):
    __tablename__ = "project_comments"
    __table_args__ = (Index("ix_project_comments_thread", "project_id", "root_id", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    root_id: Mapped[int | None] = mapped_column(ForeignKey("project_comments.id", ondelete="SET NULL"))
    reply_to_id: Mapped[int | None] = mapped_column(ForeignKey("project_comments.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_previous_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

class ReleaseComment(Base):
    __tablename__ = "release_comments"
    __table_args__ = (Index("ix_release_comments_thread", "release_id", "root_id", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    root_id: Mapped[int | None] = mapped_column(ForeignKey("release_comments.id", ondelete="SET NULL"))
    reply_to_id: Mapped[int | None] = mapped_column(ForeignKey("release_comments.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    moderation_previous_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

class DirectConversation(Base):
    __tablename__ = "direct_conversations"
    __table_args__ = (UniqueConstraint("lower_user_id", "higher_user_id", name="uq_direct_conversations_pair"), CheckConstraint("lower_user_id < higher_user_id", name="ck_direct_conversations_order"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    lower_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    higher_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime)

class DirectConversationParticipant(Base):
    __tablename__ = "direct_conversation_participants"
    __table_args__ = (Index("ix_direct_participants_user", "user_id", "archived", "conversation_id"),)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("direct_conversations.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    last_read_message_id: Mapped[int | None] = mapped_column(BigInteger)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)

class DirectMessage(Base):
    __tablename__ = "direct_messages"
    __table_args__ = (Index("ix_direct_messages_conversation", "conversation_id", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("direct_conversations.id", ondelete="CASCADE"))
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("recipient_id", "event_key", name="uq_notifications_event"), Index("ix_notifications_recipient_read", "recipient_id", "read_at", "id"), Index("ix_notifications_recipient_id", "recipient_id", "id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    event_key: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[int] = mapped_column(BigInteger)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class ReleaseNotificationJob(Base):
    __tablename__ = "release_notification_jobs"
    __table_args__ = (Index("ix_release_notification_jobs_pending", "completed", "release_id"),)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id", ondelete="CASCADE"), primary_key=True)
    last_follow_id: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    max_follow_id: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

class CommunicationPreference(Base):
    __tablename__ = "communication_preferences"
    __table_args__ = (CheckConstraint("message_policy IN ('following', 'everyone', 'nobody')", name="ck_communication_message_policy"),)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    message_policy: Mapped[str] = mapped_column(String(20), default="following")
    notification_flags: Mapped[int] = mapped_column(Integer, default=2047)

class UserBlock(Base):
    __tablename__ = "user_blocks"
    __table_args__ = (CheckConstraint("blocker_id <> blocked_id", name="ck_user_blocks_not_self"), Index("ix_user_blocks_blocked", "blocked_id", "blocker_id"))
    blocker_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    blocked_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

class ContentReport(Base):
    __tablename__ = "content_reports"
    __table_args__ = (UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_content_reports_once"), Index("ix_content_reports_status", "status", "created_at", "id"), Index("ix_reports_reporter_id", "reporter_id", "id"), CheckConstraint("target_type IN ('discussion', 'discussion_reply', 'project_comment', 'release_comment', 'message', 'project', 'developer', 'organization', 'release')", name="ck_content_reports_target"), CheckConstraint("reason IN ('spam', 'harassment', 'abuse', 'inappropriate', 'privacy', 'other')", name="ck_content_reports_reason"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    target_type: Mapped[str] = mapped_column(String(30))
    target_id: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(String(2000), default="")
    message_evidence: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="received")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    target_author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_report_target_author"), nullable=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_report_reviewer"), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)



class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    moderation_restricted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class OrganizationMember(Base):
    __tablename__ = "organization_members"
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))


class OrganizationInvite(Base):
    __tablename__ = "organization_invites"
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    inviter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_org_invite_inviter"), nullable=True)


class OrganizationTeam(Base):
    __tablename__ = "organization_teams"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))


class OrganizationTeamMember(Base):
    __tablename__ = "organization_team_members"
    team_id: Mapped[int] = mapped_column(ForeignKey("organization_teams.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)


class OrganizationProject(Base):
    __tablename__ = "organization_projects"
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    owned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class ProjectCollaborator(Base):
    __tablename__ = "project_collaborators"
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    inviter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_project_collaborator_inviter"), nullable=True)


class ProjectTeamGrant(Base):
    __tablename__ = "project_team_grants"
    __table_args__ = (CheckConstraint("role IN ('contributor', 'editor', 'release_manager')", name="ck_project_team_grant_role"),)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("organization_teams.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))


class ProjectOwnershipTransfer(Base):
    __tablename__ = "project_ownership_transfers"
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    source_org_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    target_org_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class ModerationAction(Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (Index("ix_moderation_actions_subject", "subject_id", "id"), Index("ix_moderation_actions_report", "report_id", "id"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("content_reports.id"), nullable=True)
    target_type: Mapped[str] = mapped_column(String(30))
    target_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ModerationPolicy(Base):
    __tablename__ = "moderation_policy"
    __table_args__ = (CheckConstraint("id = 1", name="ck_moderation_policy_single"), CheckConstraint("reports_per_hour BETWEEN 1 AND 10", name="ck_moderation_policy_limit"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    intake_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    reports_per_hour: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class BetaOnboarding(Base):
    __tablename__ = "beta_onboarding"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class BetaPolicyAcceptance(Base):
    __tablename__ = "beta_policy_acceptances"
    __table_args__ = (Index("ix_beta_acceptances_user_id", "user_id", "id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    terms_version: Mapped[str] = mapped_column(String(40))
    privacy_version: Mapped[str] = mapped_column(String(40))
    fingerprint: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class BetaFeedback(Base):
    __tablename__ = "beta_feedback"
    __table_args__ = (Index("ix_beta_feedback_user_id", "user_id", "id"), Index("ix_beta_feedback_status_id", "status", "id"), CheckConstraint("status IN ('open', 'in_review', 'resolved', 'closed', 'withdrawn')", name="ck_beta_feedback_status"), CheckConstraint("category IN ('bug', 'idea', 'accessibility', 'other')", name="ck_beta_feedback_category"))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open", server_default="open")
    response: Mapped[str] = mapped_column(Text, default="")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"
    __table_args__ = (
        Index("ix_privacy_requests_user_id", "user_id", "id"),
        Index("ix_privacy_requests_status_id", "status", "id"),
        Index("ix_privacy_requests_retention", "status", "updated_at"),
        CheckConstraint("kind IN ('access', 'correction', 'deletion', 'other')", name="ck_privacy_request_kind"),
        CheckConstraint("status IN ('open', 'in_review', 'closed', 'withdrawn')", name="ck_privacy_request_status"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text, default="")
    response: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open", server_default="open")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    text_cleared_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
