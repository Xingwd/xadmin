from app.core.permissions import (
    SYSTEM_PERMISSION_CODES,
    SYSTEM_PERMISSIONS,
    PermissionCode,
    get_permission_spec,
)


class TestPermissionRegistry:
    def test_codes_follow_three_segments(self) -> None:
        for spec in SYSTEM_PERMISSIONS:
            assert spec.code.value.count(":") == 2

    def test_registry_has_no_duplicates(self) -> None:
        codes = [spec.code.value for spec in SYSTEM_PERMISSIONS]
        assert len(codes) == len(set(codes))
        assert set(codes) == set(SYSTEM_PERMISSION_CODES)

    def test_get_permission_spec(self) -> None:
        spec = get_permission_spec(PermissionCode.SYSTEM_USER_READ.value)
        assert spec is not None
        assert spec.title
        assert spec.menu_code == "system.users"

    def test_get_unknown_permission_spec(self) -> None:
        assert get_permission_spec("nope:nope:nope") is None
