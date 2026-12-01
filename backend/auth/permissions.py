from enum import StrEnum


class Role(StrEnum):
    VIEWER = "VIEWER"
    L1 = "L1"
    L2 = "L2"
    ADMIN = "ADMIN"
    DEMO = "DEMO"


class Permission(StrEnum):
    READ = "operations:read"
    CREATE = "incident:create"
    UPDATE = "incident:update"
    DELETE = "incident:delete"
    INVESTIGATE = "investigation:start"
    PROPOSE = "remediation:propose"
    REVIEW = "remediation:review"
    KNOWLEDGE = "knowledge:manage"
    USERS = "security:users"
    AUDIT = "security:audit"


_VIEWER = frozenset({Permission.READ})
_L1 = _VIEWER | {Permission.CREATE, Permission.UPDATE, Permission.INVESTIGATE, Permission.PROPOSE}
_L2 = _L1 | {Permission.REVIEW, Permission.KNOWLEDGE}
GRANTS = {
    Role.VIEWER: _VIEWER,
    Role.L1: _L1,
    Role.L2: _L2,
    Role.DEMO: _L1 | {Permission.REVIEW},
    Role.ADMIN: _L2 | {Permission.DELETE, Permission.USERS, Permission.AUDIT},
}
