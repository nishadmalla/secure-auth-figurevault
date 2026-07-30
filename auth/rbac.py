def require_admin(user_data: dict) -> bool:
    """Check if user has admin role."""
    return user_data.get("is_admin", False)


def require_user(user_data: dict) -> bool:
    """Check if user has regular user role."""
    return not user_data.get("is_admin", False)
