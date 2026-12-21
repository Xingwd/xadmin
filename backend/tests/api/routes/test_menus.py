from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from app.core.config import settings
from app.crud import menu as menu_crud
from app.crud import permission as permission_crud
from app.models.menu import Menu, MenuItemType
from app.models.permission import Permission
from tests.utils.menu import create_random_menu
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import random_email, random_lower_string


def _menu_payload(code: str, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"code": code, "title": "测试菜单"}
    payload.update(overrides)
    return payload


def test_read_menus_requires_permission(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/menus/", headers=normal_user_token_headers)
    assert r.status_code == 403
    assert r.json()["detail"] == "Not enough permissions"


def test_read_menu_tree_nests_children(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    root_code = random_lower_string()
    child_code = random_lower_string()
    root = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="根目录"),
    )
    assert root.status_code == 201
    root_menu = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root_menu is not None
    child = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(
            child_code,
            title="子菜单",
            parent_id=str(root_menu.id),
            menu_item_type="tab",
            path=child_code,
        ),
    )
    assert child.status_code == 201

    r = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"limit": 100},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    tree = r.json()["data"]
    root_node = next(item for item in tree if item["code"] == root_code)
    assert [item["code"] for item in root_node["children"]] == [child_code]


def test_read_menu_tree_returns_total_count(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"limit": 100},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    body = r.json()
    expected_roots = db.exec(select(Menu).where(col(Menu.parent_id).is_(None))).all()
    assert body["count"] == len(expected_roots)
    assert len(body["data"]) == min(len(expected_roots), 100)


def test_read_menu_tree_paginates_top_level_trees_with_children(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    for index in range(3):
        code = f"{prefix}-root-{index}"
        response = client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=_menu_payload(code, title=f"顶层根 {index}", weight=2000 + index),
        )
        assert response.status_code == 201
        root = menu_crud.get_menu_by_code(session=db, code=code)
        assert root is not None
        child = client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=_menu_payload(
                f"{prefix}-child-{index}",
                title=f"顶层子 {index}",
                parent_id=str(root.id),
                weight=10,
            ),
        )
        assert child.status_code == 201

    first = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"skip": 0, "limit": 2},
        headers=superuser_token_headers,
    )
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["count"] >= 3
    assert [node["code"] for node in first_body["data"]] == [
        f"{prefix}-root-2",
        f"{prefix}-root-1",
    ]
    assert [child["code"] for child in first_body["data"][0]["children"]] == [
        f"{prefix}-child-2"
    ]

    second = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"skip": 2, "limit": 1},
        headers=superuser_token_headers,
    )
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["count"] == first_body["count"]
    assert [node["code"] for node in second_body["data"]] == [f"{prefix}-root-0"]
    assert [child["code"] for child in second_body["data"][0]["children"]] == [
        f"{prefix}-child-0"
    ]


def test_read_menu_tree_sorts_children_by_weight_desc(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    root_code = f"{prefix}-root"
    root_response = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="排序根", weight=3000),
    )
    assert root_response.status_code == 201
    root = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root is not None
    for suffix, weight in (("low", 1), ("high", 100), ("mid", 50)):
        response = client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=_menu_payload(
                f"{prefix}-{suffix}",
                title=f"子 {suffix}",
                parent_id=str(root.id),
                weight=weight,
            ),
        )
        assert response.status_code == 201

    r = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"limit": 1},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    node = r.json()["data"][0]
    assert node["code"] == root_code
    assert [child["code"] for child in node["children"]] == [
        f"{prefix}-high",
        f"{prefix}-mid",
        f"{prefix}-low",
    ]


def test_read_menu_tree_quick_search_returns_flat_matches(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    root_code = random_lower_string()
    child_code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="根目录"),
    )
    root_menu = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root_menu is not None
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(child_code, title="子菜单", parent_id=str(root_menu.id)),
    )

    r = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"quick_search": child_code},
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    codes = [item["code"] for item in r.json()["data"]]
    assert codes == [child_code]


def test_create_tab_menu_autofills_component_with_code(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, menu_item_type="tab", path=code),
    )
    assert r.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.component == code


def test_create_iframe_and_link_menus_require_url(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    for menu_item_type in ("iframe", "link"):
        r = client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=_menu_payload(random_lower_string(), menu_item_type=menu_item_type),
        )
        assert r.status_code == 400
        assert r.json()["detail"] == "An iframe/link menu requires a url"


def test_create_iframe_menu_with_url(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(
            code, menu_item_type="iframe", url="https://example.com/report"
        ),
    )
    assert r.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.menu_item_type == "iframe"
    assert menu.url == "https://example.com/report"


def test_create_link_menu_with_url(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, menu_item_type="link", url="https://example.org"),
    )
    assert r.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.menu_item_type == "link"
    assert menu.url == "https://example.org"


def test_create_menu_rejects_duplicate_code(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = random_lower_string()
    payload = _menu_payload(code)
    assert (
        client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=payload,
        ).status_code
        == 201
    )
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=payload,
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Menu code already exists"


def test_create_menu_rejects_missing_parent(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(
            random_lower_string(), parent_id="00000000-0000-0000-0000-000000000000"
        ),
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Parent menu not found"


def test_create_menu_rejects_missing_visibility_permission(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(
            random_lower_string(),
            visibility_permission_id="00000000-0000-0000-0000-000000000000",
        ),
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Visibility permission not found"


def test_create_menu_with_existing_visibility_permission(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    permission = db.exec(
        select(Permission).where(Permission.code == "system:menu:read")
    ).one()
    code = random_lower_string()
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, visibility_permission_id=str(permission.id)),
    )
    assert r.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.visibility_permission_id == permission.id


def test_read_menu_by_id(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, title="详情菜单", icon="i-lucide-home", weight=7),
    )
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    r = client.get(
        f"{settings.API_V1_STR}/menus/{menu.id}", headers=superuser_token_headers
    )
    assert r.status_code == 200
    data = r.json()
    assert data["code"] == code
    assert data["icon"] == "i-lucide-home"
    assert data["weight"] == 7


def test_read_menu_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/menus/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Menu not found"


def test_read_menu_options(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, title="可选项"),
    )
    r = client.get(
        f"{settings.API_V1_STR}/menus/options", headers=superuser_token_headers
    )
    assert r.status_code == 200
    options = r.json()
    assert any(item["code"] == code and item["title"] == "可选项" for item in options)


def test_menu_options_accessible_to_permission_manager(
    client: TestClient, db: Session
) -> None:

    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:permission:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/menus/", headers=headers).status_code == 403
    )
    r = client.get(f"{settings.API_V1_STR}/menus/options", headers=headers)
    assert r.status_code == 200


def test_menu_write_routes_require_permissions(client: TestClient, db: Session) -> None:

    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    payload = _menu_payload(random_lower_string())
    assert (
        client.post(
            f"{settings.API_V1_STR}/menus/", headers=headers, json=payload
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{settings.API_V1_STR}/menus/00000000-0000-0000-0000-000000000000",
            headers=headers,
            json={"title": "x"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"{settings.API_V1_STR}/menus/00000000-0000-0000-0000-000000000000",
            headers=headers,
        ).status_code
        == 403
    )


def test_update_menu_visibility_permission_toggles_user_menu(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    created = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, title="可见性切换", menu_item_type="tab", path=code),
    )
    assert created.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    user_headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )

    def visible() -> bool:
        r = client.get(f"{settings.API_V1_STR}/menus/me", headers=user_headers)
        assert r.status_code == 200
        return code in _flatten_codes(r.json())

    assert visible() is True

    attach = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"visibility_permission_id": str(permission.id)},
    )
    assert attach.status_code == 200
    assert visible() is False

    detach = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"visibility_permission_id": None},
    )
    assert detach.status_code == 200
    assert visible() is True


def test_update_menu_parent_and_weight_reorders_tree(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    prefix = random_lower_string()[:12]
    first_code = f"{prefix}-first"
    second_code = f"{prefix}-second"
    moving_code = f"{prefix}-moving"
    for code, title, weight in (
        (first_code, "第一父", 5000),
        (second_code, "第二父", 4000),
    ):
        response = client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=_menu_payload(code, title=title, weight=weight),
        )
        assert response.status_code == 201
    moving = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(moving_code, title="移动菜单", weight=1),
    )
    assert moving.status_code == 201
    moving_menu = menu_crud.get_menu_by_code(session=db, code=moving_code)
    first_parent = menu_crud.get_menu_by_code(session=db, code=first_code)
    assert moving_menu is not None and first_parent is not None

    attach = client.put(
        f"{settings.API_V1_STR}/menus/{moving_menu.id}",
        headers=superuser_token_headers,
        json={"parent_id": str(first_parent.id), "weight": 10},
    )
    assert attach.status_code == 200

    tree = client.get(
        f"{settings.API_V1_STR}/menus/",
        params={"limit": 100},
        headers=superuser_token_headers,
    )
    assert tree.status_code == 200
    by_code = {node["code"]: node for node in tree.json()["data"]}
    assert [child["code"] for child in by_code[first_code]["children"]] == [moving_code]
    assert by_code[second_code]["children"] == []


def test_update_menu_fields_and_parent(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    root_code = random_lower_string()
    child_code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="根目录"),
    )
    root = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root is not None
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(child_code, title="子菜单"),
    )
    child = menu_crud.get_menu_by_code(session=db, code=child_code)
    assert child is not None
    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()

    r = client.put(
        f"{settings.API_V1_STR}/menus/{child.id}",
        headers=superuser_token_headers,
        json={
            "title": "改名后的子菜单",
            "parent_id": str(root.id),
            "weight": 42,
            "icon": "i-lucide-users",
            "visibility_permission_id": str(permission.id),
        },
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Menu, child.id)
    assert updated is not None
    assert updated.title == "改名后的子菜单"
    assert updated.parent_id == root.id
    assert updated.weight == 42
    assert updated.icon == "i-lucide-users"
    assert updated.visibility_permission_id == permission.id


def test_update_menu_to_tab_autofills_component(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, title="目录"),
    )
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.component is None

    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"menu_item_type": "tab", "path": code},
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Menu, menu.id)
    assert updated is not None
    assert updated.component == code


def test_update_tab_menu_with_blank_component_keeps_code_default(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    created = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, menu_item_type="tab", path=code),
    )
    assert created.status_code == 201
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.component == code

    # 表单把留空（自动取 code）的 component 作为 null 提交
    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={
            "title": "改名后的路由菜单",
            "menu_item_type": "tab",
            "path": code,
            "component": None,
        },
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Menu, menu.id)
    assert updated is not None
    assert updated.title == "改名后的路由菜单"
    assert updated.component == code


def test_update_menu_code_updates_autofilled_component(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, menu_item_type="tab", path=code),
    )
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    new_code = random_lower_string()

    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"code": new_code},
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Menu, menu.id)
    assert updated is not None
    assert updated.code == new_code
    assert updated.component == new_code


def test_update_menu_rejects_self_or_descendant_parent(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    root_code = random_lower_string()
    child_code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="根目录"),
    )
    root = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root is not None
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(child_code, title="子菜单", parent_id=str(root.id)),
    )
    child = menu_crud.get_menu_by_code(session=db, code=child_code)
    assert child is not None

    self_parent = client.put(
        f"{settings.API_V1_STR}/menus/{root.id}",
        headers=superuser_token_headers,
        json={"parent_id": str(root.id)},
    )
    assert self_parent.status_code == 400
    assert self_parent.json()["detail"] == "Parent menu cannot be a descendant"

    descendant_parent = client.put(
        f"{settings.API_V1_STR}/menus/{root.id}",
        headers=superuser_token_headers,
        json={"parent_id": str(child.id)},
    )
    assert descendant_parent.status_code == 400
    assert descendant_parent.json()["detail"] == "Parent menu cannot be a descendant"


def test_update_menu_rejects_duplicate_code(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    first_code = random_lower_string()
    second_code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(first_code),
    )
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(second_code),
    )
    second = menu_crud.get_menu_by_code(session=db, code=second_code)
    assert second is not None

    r = client.put(
        f"{settings.API_V1_STR}/menus/{second.id}",
        headers=superuser_token_headers,
        json={"code": first_code},
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Menu code already exists"


def test_update_menu_requires_url_for_link(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code),
    )
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None

    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"menu_item_type": "link"},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "An iframe/link menu requires a url"


def test_update_menu_can_clear_item_type_to_directory(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(code, menu_item_type="tab", path=code),
    )
    menu = menu_crud.get_menu_by_code(session=db, code=code)
    assert menu is not None
    assert menu.menu_item_type == "tab"

    r = client.put(
        f"{settings.API_V1_STR}/menus/{menu.id}",
        headers=superuser_token_headers,
        json={"menu_item_type": None, "component": None, "path": None, "url": None},
    )
    assert r.status_code == 200
    db.expire_all()
    updated = db.get(Menu, menu.id)
    assert updated is not None
    assert updated.menu_item_type is None


def test_update_menu_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.put(
        f"{settings.API_V1_STR}/menus/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
        json={"title": "x"},
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Menu not found"


def test_delete_menu_lifts_children_and_clears_permission_grouping(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    root_code = random_lower_string()
    child_code = random_lower_string()
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(root_code, title="根目录"),
    )
    root = menu_crud.get_menu_by_code(session=db, code=root_code)
    assert root is not None
    client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=_menu_payload(child_code, title="子菜单", parent_id=str(root.id)),
    )
    child = menu_crud.get_menu_by_code(session=db, code=child_code)
    assert child is not None
    permission = db.exec(
        select(Permission).where(Permission.code == "system:user:read")
    ).one()
    permission.menu_id = root.id
    db.add(permission)
    db.commit()
    root_id = root.id

    r = client.delete(
        f"{settings.API_V1_STR}/menus/{root_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["message"] == "Menu deleted successfully"
    db.expire_all()
    assert db.get(Menu, root_id) is None
    lifted = db.get(Menu, child.id)
    assert lifted is not None
    assert lifted.parent_id is None
    refreshed_permission = db.get(Permission, permission.id)
    assert refreshed_permission is not None
    assert refreshed_permission.menu_id is None


def test_delete_menu_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/menus/00000000-0000-0000-0000-000000000000",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "Menu not found"


def _flatten_codes(nodes: list[dict[str, object]]) -> list[str]:
    codes: list[str] = []
    for node in nodes:
        codes.append(str(node["code"]))
        children = node.get("children")
        if isinstance(children, list):
            codes.extend(_flatten_codes(children))
    return codes


def _permission(db: Session, code: str) -> Permission:
    permission = db.exec(select(Permission).where(Permission.code == code)).one()
    return permission


def test_my_menus_requires_authentication(client: TestClient) -> None:
    r = client.get(f"{settings.API_V1_STR}/menus/me")
    assert r.status_code == 401


def test_my_menus_are_authenticated_request_only(
    client: TestClient, db: Session
) -> None:

    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_my_menus_visible_without_visibility_permission_for_all_logged_in_users(
    client: TestClient, db: Session
) -> None:

    public_code = random_lower_string()
    create_random_menu(db, code=public_code)
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    assert public_code in _flatten_codes(r.json())


def test_my_menus_filter_by_visibility_permission(
    client: TestClient, db: Session
) -> None:

    permission = _permission(db, "system:user:read")
    public_code = random_lower_string()
    restricted_code = random_lower_string()
    create_random_menu(db, code=public_code)
    create_random_menu(db, code=restricted_code, visibility_permission_id=permission.id)

    without = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=without)
    assert r.status_code == 200
    codes = _flatten_codes(r.json())
    assert public_code in codes
    assert restricted_code not in codes

    with_permission = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=with_permission)
    assert r.status_code == 200
    codes = _flatten_codes(r.json())
    assert public_code in codes
    assert restricted_code in codes


def test_my_menus_different_identities_see_different_trees(
    client: TestClient, db: Session
) -> None:

    user_menu_code = random_lower_string()
    role_menu_code = random_lower_string()
    create_random_menu(
        db,
        code=user_menu_code,
        visibility_permission_id=_permission(db, "system:user:read").id,
    )
    create_random_menu(
        db,
        code=role_menu_code,
        visibility_permission_id=_permission(db, "system:role:read").id,
    )

    user_headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    role_headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:role:read"],
        db=db,
    )

    user_codes = _flatten_codes(
        client.get(f"{settings.API_V1_STR}/menus/me", headers=user_headers).json()
    )
    role_codes = _flatten_codes(
        client.get(f"{settings.API_V1_STR}/menus/me", headers=role_headers).json()
    )
    assert user_menu_code in user_codes
    assert role_menu_code not in user_codes
    assert role_menu_code in role_codes
    assert user_menu_code not in role_codes


def test_my_menus_tree_keeps_parent_chain_and_drops_empty_directory(
    client: TestClient, db: Session
) -> None:

    permission = _permission(db, "system:user:read")
    parent = create_random_menu(db, title="父目录", menu_item_type=None, weight=10)
    child_code = random_lower_string()
    create_random_menu(
        db,
        code=child_code,
        parent_id=parent.id,
        visibility_permission_id=permission.id,
        weight=5,
    )
    empty_parent = create_random_menu(db, title="空目录", menu_item_type=None, weight=9)
    create_random_menu(
        db,
        parent_id=empty_parent.id,
        visibility_permission_id=_permission(db, "system:role:read").id,
    )

    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    tree = r.json()
    root_codes = [node["code"] for node in tree]
    assert parent.code in root_codes
    assert empty_parent.code not in root_codes
    parent_node = next(node for node in tree if node["code"] == parent.code)
    assert [child["code"] for child in parent_node["children"]] == [child_code]


def test_my_menus_supports_tab_iframe_and_link_item_types(
    client: TestClient, db: Session
) -> None:

    tab_code = random_lower_string()
    iframe_code = random_lower_string()
    link_code = random_lower_string()
    create_random_menu(db, code=tab_code, menu_item_type=MenuItemType.tab)
    create_random_menu(
        db,
        code=iframe_code,
        menu_item_type=MenuItemType.iframe,
        url="https://example.com/embed",
    )
    create_random_menu(
        db,
        code=link_code,
        menu_item_type=MenuItemType.link,
        url="https://example.org",
    )

    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    by_code = {node["code"]: node for node in r.json()}
    assert by_code[tab_code]["menu_item_type"] == "tab"
    assert by_code[iframe_code]["menu_item_type"] == "iframe"
    assert by_code[iframe_code]["url"] == "https://example.com/embed"
    assert by_code[link_code]["menu_item_type"] == "link"
    assert by_code[link_code]["url"] == "https://example.org"


def test_my_menus_hides_disabled_menu(client: TestClient, db: Session) -> None:

    disabled_code = random_lower_string()
    create_random_menu(db, code=disabled_code, status=False)

    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    assert disabled_code not in _flatten_codes(r.json())


def test_my_menus_orders_siblings_by_weight_desc(
    client: TestClient, db: Session
) -> None:

    low_code = random_lower_string()
    high_code = random_lower_string()
    create_random_menu(db, code=low_code, weight=1)
    create_random_menu(db, code=high_code, weight=100)
    headers = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert r.status_code == 200
    codes = _flatten_codes(r.json())
    assert codes.index(high_code) < codes.index(low_code)


def test_my_menus_superuser_sees_all_menus(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:

    restricted_code = random_lower_string()
    create_random_menu(
        db,
        code=restricted_code,
        visibility_permission_id=_permission(db, "system:user:read").id,
    )
    r = client.get(f"{settings.API_V1_STR}/menus/me", headers=superuser_token_headers)
    assert r.status_code == 200
    assert restricted_code in _flatten_codes(r.json())


def test_my_menus_uses_ui_only_permission(client: TestClient, db: Session) -> None:

    custom_code = f"ui:{random_lower_string()[:10]}:report"
    custom = permission_crud.create_custom_permission(
        session=db,
        code=custom_code,
        title="查看报表",
        description=None,
        menu_id=None,
    )
    menu_code = random_lower_string()
    menu = create_random_menu(db, code=menu_code, visibility_permission_id=custom.id)

    try:
        without = authentication_token_from_email(
            client=client, email=random_email(), db=db
        )
        assert menu_code not in _flatten_codes(
            client.get(f"{settings.API_V1_STR}/menus/me", headers=without).json()
        )
        granted = authentication_token_from_email(
            client=client,
            email=random_email(),
            permission_codes=[custom_code],
            db=db,
        )
        assert menu_code in _flatten_codes(
            client.get(f"{settings.API_V1_STR}/menus/me", headers=granted).json()
        )
    finally:
        # UI-only 权限不属于种子数据，清掉以免影响其他测试对目录的断言
        stored_menu = db.get(Menu, menu.id)
        if stored_menu is not None:
            db.delete(stored_menu)
            db.commit()
        stored_permission = db.get(Permission, custom.id)
        if stored_permission is not None:
            db.delete(stored_permission)
            db.commit()


def test_menu_visibility_does_not_grant_or_deny_api_access(
    client: TestClient, db: Session
) -> None:
    """Menu visibility only controls navigation; APIs are authorized by Permission."""

    create_random_menu(
        db,
        code=random_lower_string(),
        visibility_permission_id=_permission(db, "system:user:read").id,
    )
    without = authentication_token_from_email(
        client=client, email=random_email(), db=db
    )
    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=without).status_code == 403
    )
    with_permission = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/users/", headers=with_permission).status_code
        == 200
    )


def test_my_menus_match_users_me_menus(client: TestClient, db: Session) -> None:

    create_random_menu(
        db,
        code=random_lower_string(),
        visibility_permission_id=_permission(db, "system:user:read").id,
    )
    create_random_menu(db, code=random_lower_string())
    headers = authentication_token_from_email(
        client=client,
        email=random_email(),
        permission_codes=["system:user:read"],
        db=db,
    )
    me = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert me.status_code == 200
    menus = client.get(f"{settings.API_V1_STR}/menus/me", headers=headers)
    assert menus.status_code == 200
    assert _flatten_codes(menus.json()) == _flatten_codes(me.json()["menus"])
