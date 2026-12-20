"""Authentication and roles for the admin API.

The risk console reaches this service only through the SSO proxy. The proxy authenticates the user and passes
the user name and the user's roles in the X-Auth-User and X-Auth-Roles headers.
"""

import functools
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, TypeVar

from fastapi import Header, HTTPException, status

Endpoint = TypeVar("Endpoint", bound=Callable[..., Any])


@dataclass(frozen=True)
class Principal:
    user: str
    roles: frozenset[str]


@functools.lru_cache(maxsize=256)
def parse_roles(header: str) -> frozenset[str]:
    return frozenset(role.strip() for role in header.split(",") if role.strip())


def current_principal(
    x_auth_user: Annotated[str | None, Header()] = None,
    x_auth_roles: Annotated[str, Header()] = "",
) -> Principal:
    if not x_auth_user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "authentication required")
    return Principal(user=x_auth_user, roles=parse_roles(x_auth_roles))


def requires_role(role: str) -> Callable[[Endpoint], Endpoint]:
    """Allow the endpoint only for callers that have `role`.

    The endpoint must receive the caller as a `principal` parameter (see current_principal).
    """

    def decorator(endpoint: Endpoint) -> Endpoint:
        @functools.wraps(endpoint)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            principal = kwargs.get("principal")
            if not isinstance(principal, Principal) or role not in principal.roles:
                raise HTTPException(status.HTTP_403_FORBIDDEN, f"requires role {role}")
            return endpoint(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
