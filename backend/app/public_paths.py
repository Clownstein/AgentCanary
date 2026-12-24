SYNTHETIC_RESOURCE_PREFIXES = (
    "/resources",
    "/research/synthetic-resources",
)

AUTHORIZATION_BOUNDARY_PREFIXES = (
    "/account",
    "/checkout",
    "/security/authorization",
    "/resources/internal",
    "/research/synthetic-resources/protected",
)


def is_synthetic_resource_path(path: str) -> bool:
    return path.startswith(SYNTHETIC_RESOURCE_PREFIXES) or path.startswith(("/account", "/checkout", "/security/authorization"))


def is_authorization_boundary_path(path: str) -> bool:
    return path.startswith(AUTHORIZATION_BOUNDARY_PREFIXES)
