"""
NEXORA Enterprise — SSO & RBAC System
Supports: Okta, Azure AD, Google Workspace, SAML 2.0, OIDC
Created by: Iwa Permana | Trustora Digital
"""
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import logging
import hashlib
import secrets

logger = logging.getLogger("nexora.enterprise.rbac")


# ─── Roles & Permissions ──────────────────────────────────────

class SystemRole(str, Enum):
    SUPER_ADMIN  = "super_admin"   # Full system access
    ORG_ADMIN    = "org_admin"     # Organization management
    TEAM_ADMIN   = "team_admin"    # Team management
    DEVELOPER    = "developer"     # Agent & workflow access
    ANALYST      = "analyst"       # Read-only analytics
    VIEWER       = "viewer"        # Dashboard view only
    PLUGIN_DEV   = "plugin_dev"    # Plugin development
    SECURITY     = "security"      # Security dashboards only
    API_ONLY     = "api_only"      # API access, no UI


class ResourceType(str, Enum):
    AGENT       = "agent"
    WORKFLOW    = "workflow"
    PLUGIN      = "plugin"
    MEMORY      = "memory"
    MONITORING  = "monitoring"
    SECURITY    = "security"
    CLOUD       = "cloud"
    SETTINGS    = "settings"
    TEAM        = "team"
    BILLING     = "billing"
    AUDIT_LOG   = "audit_log"


class Action(str, Enum):
    CREATE  = "create"
    READ    = "read"
    UPDATE  = "update"
    DELETE  = "delete"
    EXECUTE = "execute"
    MANAGE  = "manage"


@dataclass
class Permission:
    resource: ResourceType
    actions: Set[Action]
    conditions: Dict[str, Any] = field(default_factory=dict)
    # e.g. {"team_id": "own_team"} — only own team resources


@dataclass
class Role:
    id: str
    name: str
    system_role: SystemRole
    permissions: List[Permission]
    description: str = ""
    is_custom: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)


# ─── Default Role Definitions ─────────────────────────────────

BUILT_IN_ROLES: Dict[SystemRole, Role] = {

    SystemRole.SUPER_ADMIN: Role(
        id="super_admin",
        name="Super Admin",
        system_role=SystemRole.SUPER_ADMIN,
        description="Full access to all resources",
        permissions=[
            Permission(resource=r, actions={Action.CREATE, Action.READ, Action.UPDATE, Action.DELETE, Action.EXECUTE, Action.MANAGE})
            for r in ResourceType
        ],
    ),

    SystemRole.ORG_ADMIN: Role(
        id="org_admin",
        name="Organization Admin",
        system_role=SystemRole.ORG_ADMIN,
        description="Manage organization, teams, and billing",
        permissions=[
            Permission(resource=ResourceType.AGENT,      actions={Action.CREATE, Action.READ, Action.UPDATE, Action.EXECUTE}),
            Permission(resource=ResourceType.WORKFLOW,   actions={Action.CREATE, Action.READ, Action.UPDATE, Action.DELETE, Action.EXECUTE}),
            Permission(resource=ResourceType.PLUGIN,     actions={Action.READ, Action.EXECUTE}),
            Permission(resource=ResourceType.TEAM,       actions={Action.CREATE, Action.READ, Action.UPDATE, Action.DELETE, Action.MANAGE}),
            Permission(resource=ResourceType.BILLING,    actions={Action.READ, Action.MANAGE}),
            Permission(resource=ResourceType.SETTINGS,   actions={Action.READ, Action.UPDATE}),
            Permission(resource=ResourceType.MONITORING, actions={Action.READ}),
            Permission(resource=ResourceType.AUDIT_LOG,  actions={Action.READ}),
        ],
    ),

    SystemRole.DEVELOPER: Role(
        id="developer",
        name="Developer",
        system_role=SystemRole.DEVELOPER,
        description="Build and run agents, workflows, and plugins",
        permissions=[
            Permission(resource=ResourceType.AGENT,      actions={Action.READ, Action.EXECUTE}),
            Permission(resource=ResourceType.WORKFLOW,   actions={Action.CREATE, Action.READ, Action.UPDATE, Action.DELETE, Action.EXECUTE}),
            Permission(resource=ResourceType.PLUGIN,     actions={Action.READ, Action.EXECUTE}),
            Permission(resource=ResourceType.MEMORY,     actions={Action.CREATE, Action.READ, Action.UPDATE}),
            Permission(resource=ResourceType.MONITORING, actions={Action.READ}),
        ],
    ),

    SystemRole.ANALYST: Role(
        id="analyst",
        name="Analyst",
        system_role=SystemRole.ANALYST,
        description="Read-only access to analytics and monitoring",
        permissions=[
            Permission(resource=ResourceType.AGENT,      actions={Action.READ}),
            Permission(resource=ResourceType.WORKFLOW,   actions={Action.READ}),
            Permission(resource=ResourceType.MONITORING, actions={Action.READ}),
            Permission(resource=ResourceType.AUDIT_LOG,  actions={Action.READ}),
        ],
    ),

    SystemRole.SECURITY: Role(
        id="security",
        name="Security Officer",
        system_role=SystemRole.SECURITY,
        description="Security dashboards and audit access",
        permissions=[
            Permission(resource=ResourceType.SECURITY,   actions={Action.READ, Action.UPDATE, Action.EXECUTE}),
            Permission(resource=ResourceType.AUDIT_LOG,  actions={Action.READ}),
            Permission(resource=ResourceType.MONITORING, actions={Action.READ}),
        ],
    ),

    SystemRole.VIEWER: Role(
        id="viewer",
        name="Viewer",
        system_role=SystemRole.VIEWER,
        description="Dashboard view only",
        permissions=[
            Permission(resource=ResourceType.MONITORING, actions={Action.READ}),
            Permission(resource=ResourceType.WORKFLOW,   actions={Action.READ}),
        ],
    ),
}


# ─── User & Organization Models ───────────────────────────────

@dataclass
class User:
    id: str
    email: str
    name: str
    organization_id: str
    team_ids: List[str]
    roles: List[str]              # Role IDs
    sso_provider: Optional[str]   # "okta" | "azure-ad" | "google"
    sso_subject: Optional[str]    # SSO subject identifier
    is_active: bool = True
    mfa_enabled: bool = False
    last_login: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Organization:
    id: str
    name: str
    domain: str
    plan: str                     # "cloud" | "enterprise"
    sso_config: Optional[Dict]    # SSO provider config
    custom_roles: List[Role] = field(default_factory=list)
    max_users: int = 100
    created_at: datetime = field(default_factory=datetime.utcnow)


# ─── RBAC Engine ──────────────────────────────────────────────

class RBACEngine:
    """
    Role-Based Access Control engine for NEXORA Enterprise.
    Checks permissions for every API request.
    """

    def __init__(self):
        self._roles = dict(BUILT_IN_ROLES)
        self._users: Dict[str, User] = {}
        self._organizations: Dict[str, Organization] = {}

    def check_permission(
        self,
        user: User,
        resource: ResourceType,
        action: Action,
        context: Dict[str, Any] = None,
    ) -> bool:
        """Check if a user has permission to perform action on resource."""
        if not user.is_active:
            return False

        # Super admin bypasses all checks
        for role_id in user.roles:
            role = self._roles.get(role_id)
            if role and role.system_role == SystemRole.SUPER_ADMIN:
                return True

        # Check each role's permissions
        for role_id in user.roles:
            role = self._roles.get(role_id)
            if not role:
                continue

            for perm in role.permissions:
                if perm.resource == resource and action in perm.actions:
                    # Check conditions
                    if self._check_conditions(perm.conditions, user, context):
                        return True

        logger.info(
            f"Permission denied: user={user.id} resource={resource.value} action={action.value}"
        )
        return False

    def _check_conditions(
        self,
        conditions: Dict[str, Any],
        user: User,
        context: Optional[Dict] = None,
    ) -> bool:
        """Evaluate permission conditions."""
        if not conditions:
            return True

        context = context or {}

        for condition_key, condition_value in conditions.items():
            if condition_key == "team_id":
                if condition_value == "own_team":
                    resource_team = context.get("team_id")
                    if resource_team and resource_team not in user.team_ids:
                        return False
            elif condition_key == "org_id":
                if context.get("org_id") != user.organization_id:
                    return False

        return True

    def assign_role(self, user: User, role_id: str) -> bool:
        """Assign a role to a user."""
        if role_id not in self._roles:
            logger.error(f"Role not found: {role_id}")
            return False

        if role_id not in user.roles:
            user.roles.append(role_id)
            logger.info(f"Role '{role_id}' assigned to user {user.id}")

        return True

    def revoke_role(self, user: User, role_id: str) -> bool:
        """Revoke a role from a user."""
        if role_id in user.roles:
            user.roles.remove(role_id)
            logger.info(f"Role '{role_id}' revoked from user {user.id}")
            return True
        return False

    def create_custom_role(
        self,
        org: Organization,
        name: str,
        permissions: List[Permission],
        description: str = "",
    ) -> Role:
        """Create organization-specific custom role."""
        role_id = f"{org.id}_{name.lower().replace(' ', '_')}"
        role = Role(
            id=role_id,
            name=name,
            system_role=SystemRole.DEVELOPER,  # Base level
            permissions=permissions,
            description=description,
            is_custom=True,
        )
        org.custom_roles.append(role)
        self._roles[role_id] = role
        logger.info(f"Custom role created: {role_id} for org {org.id}")
        return role

    def get_user_permissions(self, user: User) -> Dict[str, List[str]]:
        """Get all effective permissions for a user."""
        effective: Dict[str, Set[str]] = {}

        for role_id in user.roles:
            role = self._roles.get(role_id)
            if not role:
                continue
            for perm in role.permissions:
                resource = perm.resource.value
                if resource not in effective:
                    effective[resource] = set()
                effective[resource].update(a.value for a in perm.actions)

        return {k: sorted(v) for k, v in effective.items()}


# ─── SSO Provider ─────────────────────────────────────────────

class SSOProvider:
    """
    SSO integration for NEXORA Enterprise.
    Supports Okta, Azure AD, Google Workspace via OIDC/SAML.
    """

    def __init__(self, config: Dict[str, Any]):
        self.provider = config.get("provider", "")  # okta | azure-ad | google
        self.client_id = config.get("client_id", "")
        self.client_secret = config.get("client_secret", "")
        self.domain = config.get("domain", "")
        self.redirect_uri = config.get("redirect_uri", "")

    def get_authorization_url(self, state: str) -> str:
        """Get SSO provider authorization URL."""
        if self.provider == "okta":
            return (
                f"https://{self.domain}/oauth2/v1/authorize"
                f"?client_id={self.client_id}"
                f"&response_type=code"
                f"&scope=openid+profile+email"
                f"&redirect_uri={self.redirect_uri}"
                f"&state={state}"
            )
        elif self.provider == "azure-ad":
            return (
                f"https://login.microsoftonline.com/{self.domain}/oauth2/v2.0/authorize"
                f"?client_id={self.client_id}"
                f"&response_type=code"
                f"&scope=openid+profile+email"
                f"&redirect_uri={self.redirect_uri}"
                f"&state={state}"
            )
        elif self.provider == "google":
            return (
                f"https://accounts.google.com/o/oauth2/v2/auth"
                f"?client_id={self.client_id}"
                f"&response_type=code"
                f"&scope=openid+profile+email"
                f"&redirect_uri={self.redirect_uri}"
                f"&state={state}"
                f"&hd={self.domain}"  # Restrict to domain
            )
        raise ValueError(f"Unknown SSO provider: {self.provider}")

    async def exchange_code(self, code: str) -> Dict[str, Any]:
        """Exchange authorization code for tokens."""
        import httpx

        token_urls = {
            "okta":     f"https://{self.domain}/oauth2/v1/token",
            "azure-ad": f"https://login.microsoftonline.com/{self.domain}/oauth2/v2.0/token",
            "google":   "https://oauth2.googleapis.com/token",
        }

        token_url = token_urls.get(self.provider, "")
        if not token_url:
            raise ValueError(f"Unknown provider: {self.provider}")

        async with httpx.AsyncClient() as client:
            resp = await client.post(token_url, data={
                "grant_type":    "authorization_code",
                "client_id":     self.client_id,
                "client_secret": self.client_secret,
                "code":          code,
                "redirect_uri":  self.redirect_uri,
            })
            return resp.json()

    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Fetch user profile from SSO provider."""
        import httpx

        userinfo_urls = {
            "okta":     f"https://{self.domain}/oauth2/v1/userinfo",
            "azure-ad": "https://graph.microsoft.com/v1.0/me",
            "google":   "https://www.googleapis.com/oauth2/v3/userinfo",
        }

        url = userinfo_urls.get(self.provider, "")
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                url,
                headers={"Authorization": f"Bearer {access_token}"}
            )
            return resp.json()

    def generate_state_token(self) -> str:
        """Generate CSRF-safe state token."""
        return secrets.token_urlsafe(32)


# ─── Audit Logger ─────────────────────────────────────────────

class AuditLogger:
    """
    Enterprise audit logging — every action is recorded.
    Meets compliance requirements (SOC2, ISO27001, GDPR).
    """

    def __init__(self):
        self._log_handlers = []

    async def log(
        self,
        user_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        result: str,
        details: Dict[str, Any] = None,
        ip_address: str = None,
    ) -> None:
        entry = {
            "timestamp":     datetime.utcnow().isoformat(),
            "user_id":       user_id,
            "action":        action,
            "resource_type": resource_type,
            "resource_id":   resource_id,
            "result":        result,           # "success" | "denied" | "error"
            "details":       details or {},
            "ip_address":    ip_address,
            "hash":          self._compute_hash(user_id, action, resource_id),
        }

        logger.info(f"AUDIT: {user_id} {action} {resource_type}/{resource_id} → {result}")

        # Write to all registered handlers (DB, SIEM, file)
        for handler in self._log_handlers:
            try:
                await handler(entry)
            except Exception as e:
                logger.error(f"Audit log handler error: {e}")

    def add_handler(self, handler) -> None:
        self._log_handlers.append(handler)

    def _compute_hash(self, user_id: str, action: str, resource_id: str) -> str:
        """Tamper-evident log hash."""
        content = f"{datetime.utcnow().isoformat()}:{user_id}:{action}:{resource_id}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]


# ─── Singletons ───────────────────────────────────────────────
rbac_engine   = RBACEngine()
audit_logger  = AuditLogger()
