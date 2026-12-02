BASELINE_ID = "glitter-mariadb-0015-source-3"
ALEMBIC_REVISION = "0015_production"

ROLES = ((1, "member"), (2, "moderator"), (3, "administrator"), (4, "developer"))

PERMISSIONS = tuple(enumerate((
    "account.read", "account.update", "admin.access", "users.read",
    "users.manage", "roles.read", "roles.manage", "audit.read",
    "catalog.read", "catalog.manage", "content.read", "social.read",
    "social.manage", "release.manage", "moderation.read",
    "moderation.manage", "moderation.enforce", "moderation.settings",
    "beta.feedback.read", "beta.feedback.manage", "privacy.requests.read",
    "privacy.requests.manage",
), 1))

GRANTS = (
    ("member", "account.read"), ("member", "account.update"),
    ("moderator", "account.read"), ("moderator", "account.update"),
    ("moderator", "users.read"),
    ("developer", "account.read"), ("developer", "account.update"),
    ("moderator", "moderation.read"), ("moderator", "moderation.manage"),
) + tuple(("administrator", name) for _, name in PERMISSIONS)

CATEGORIES = (
    ("Web Application", "web-application"), ("Mobile Application", "mobile-application"),
    ("Desktop Application", "desktop-application"), ("Developer Tools", "developer-tools"),
    ("AI & Machine Learning", "ai-machine-learning"), ("Data & Analytics", "data-analytics"),
    ("Infrastructure", "infrastructure"), ("Security", "security"),
    ("Library & Framework", "library-framework"), ("Game Development", "game-development"),
    ("IoT & Embedded", "iot-embedded"), ("CLI & Automation", "cli-automation"),
    ("Education", "education"), ("Other", "other"),
)

TECHNOLOGIES = (
    ("programming_language", ("Python", "PHP", "JavaScript", "TypeScript", "Java", "Kotlin", "C", "C++", "C#", "Go", "Rust", "Ruby", "Swift")),
    ("framework", ("FastAPI", "Django", "Flask", "Laravel", "Symfony", "React", "Vue", "Angular", "Svelte", "Next.js", "Nuxt", "Spring Boot")),
    ("library", ("SQLAlchemy", "Jinja2")),
    ("database", ("MariaDB", "MySQL", "PostgreSQL", "SQLite", "Redis", "MongoDB")),
    ("infrastructure", ("Linux", "Nginx", "Apache", "Docker", "Kubernetes")),
    ("cloud_devops", ("GitHub Actions",)),
    ("development_tool", ("Git", "VS Code")),
    ("protocol", ("REST API", "WebSocket", "GraphQL")),
    ("other", ("HTML", "CSS")),
)

MODERATION_POLICY = {"id": 1, "intake_enabled": True, "reports_per_hour": 10}


def technology_slug(name):
    return name.lower().replace(" ", "-").replace("+", "-plus").replace("#", "-sharp").replace(".", "-")
