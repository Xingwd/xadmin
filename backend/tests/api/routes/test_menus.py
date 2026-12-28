from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.crud import menu as menu_crud
from app.models import MenuCreate, MenuItemType, Permission
from tests.utils.user import authentication_token_from_username
from tests.utils.utils import random_lower_string


def _menu_codes(nodes: list[dict[str, object]]) -> list[str]:
    return [str(node["code"]) for node in nodes]


def test_me_menus_hide_disabled_and_unpermitted_menus(
    client: TestClient, db: Session
) -> None:
    permission = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()
    directory = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Hidden Dir"),
    )
    visible = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Visible",
            parent_id=directory.id,
            menu_item_type=MenuItemType.tab,
            path="visible",
            component="visible",
        ),
    )
    disabled = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Disabled",
            menu_item_type=MenuItemType.tab,
            path="disabled",
            component="disabled",
            status=False,
        ),
    )
    hidden = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Needs Permission",
            menu_item_type=MenuItemType.tab,
            path="hidden",
            component="hidden",
            visibility_permission_id=permission.id,
        ),
    )

    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 200
    roots = r.json()["menus"]
    root_codes = _menu_codes(roots)
    assert directory.code in root_codes
    assert disabled.code not in root_codes
    assert hidden.code not in root_codes

    directory_node = next(item for item in roots if item["code"] == directory.code)
    assert _menu_codes(directory_node["children"]) == [visible.code]


def test_me_menus_show_menu_when_permission_is_granted(
    client: TestClient, db: Session
) -> None:
    permission = db.exec(
        select(Permission).where(Permission.code == "system:role:read")
    ).one()
    menu = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Granted",
            menu_item_type=MenuItemType.tab,
            path="granted",
            component="granted",
            visibility_permission_id=permission.id,
        ),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:role:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert menu.code in _menu_codes(r.json()["menus"])


def test_me_menus_drop_empty_directory(client: TestClient, db: Session) -> None:
    directory = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Empty Dir"),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert directory.code not in _menu_codes(r.json()["menus"])


def test_me_menus_show_parent_chain_for_visible_child(
    client: TestClient, db: Session
) -> None:
    parent = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Parent"),
    )
    child = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(
            code=random_lower_string(),
            title="Child",
            parent_id=parent.id,
            menu_item_type=MenuItemType.tab,
            path="child",
            component="child",
        ),
    )
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    root = next(item for item in r.json()["menus"] if item["code"] == parent.code)
    assert _menu_codes(root["children"]) == [child.code]


def test_read_menu_options(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    menu = menu_crud.create_menu(
        session=db,
        menu_in=MenuCreate(code=random_lower_string(), title="Options Menu"),
    )
    r = client.get(
        f"{settings.API_V1_STR}/menus/options", headers=superuser_token_headers
    )
    assert r.status_code == 200
    options = r.json()
    option = next(item for item in options if item["id"] == str(menu.id))
    assert option["code"] == menu.code
    assert option["title"] == "Options Menu"
    assert option["parent_id"] is None


def test_menu_options_accessible_to_permission_manager(
    client: TestClient, db: Session
) -> None:
    """权限管理员配置菜单分组时需要菜单选项。"""
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:permission:read"],
        db=db,
    )
    r = client.get(f"{settings.API_V1_STR}/menus/options", headers=headers)
    assert r.status_code == 200
    assert any(item["code"] == "system.users" for item in r.json())


def test_menu_options_require_related_permission(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/menus/options", headers=normal_user_token_headers
    )
    assert r.status_code == 403


def test_create_directory_menu_and_read_tree(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"test.dir_{random_lower_string()[:8]}"
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={"code": code, "title": "测试目录", "path": "test-dir"},
    )
    assert r.status_code == 201
    created = r.json()
    assert created["code"] == code
    assert created["menu_item_type"] is None

    r = client.get(f"{settings.API_V1_STR}/menus/", headers=superuser_token_headers)
    assert r.status_code == 200
    root = next(item for item in r.json()["data"] if item["code"] == code)
    assert root["title"] == "测试目录"
    assert root["path"] == "test-dir"


def test_create_tab_menu_defaults_component_to_code(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"test.tab_{random_lower_string()[:8]}"
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": code,
            "title": "测试页面",
            "menu_item_type": "tab",
            "path": "test/tab",
        },
    )
    assert r.status_code == 201
    assert r.json()["component"] == code


def test_create_menu_rejects_file_path_component(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.path_{random_lower_string()[:8]}",
            "title": "文件路径",
            "menu_item_type": "tab",
            "path": "test/path",
            "component": "/src/views/home.vue",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Menu component must be a logical component name"


def test_create_iframe_and_link_menus_need_no_component(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    iframe_code = f"test.iframe_{random_lower_string()[:8]}"
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": iframe_code,
            "title": "内嵌页",
            "menu_item_type": "iframe",
            "path": "test/iframe",
            "url": "https://example.com/embed",
        },
    )
    assert r.status_code == 201
    assert r.json()["menu_item_type"] == "iframe"
    assert r.json()["component"] is None

    link_code = f"test.link_{random_lower_string()[:8]}"
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": link_code,
            "title": "外链",
            "menu_item_type": "link",
            "url": "https://example.com",
        },
    )
    assert r.status_code == 201
    assert r.json()["menu_item_type"] == "link"
    assert r.json()["component"] is None


def test_create_iframe_menu_requires_url(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.nourl_{random_lower_string()[:8]}",
            "title": "缺链接",
            "menu_item_type": "iframe",
            "path": "test/nourl",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "An iframe/link menu requires a url"


def test_parent_menu_must_be_a_directory(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    parent = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.tab_parent_{random_lower_string()[:8]}",
            "title": "页面不能作为父级",
            "menu_item_type": "tab",
            "path": "test/tab-parent",
        },
    ).json()
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.child_{random_lower_string()[:8]}",
            "title": "子菜单",
            "parent_id": parent["id"],
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Parent menu must be a directory"


def test_create_menu_duplicate_code_and_unknown_parent(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"test.dup_{random_lower_string()[:8]}"
    body = {"code": code, "title": "重复"}
    assert (
        client.post(
            f"{settings.API_V1_STR}/menus/",
            headers=superuser_token_headers,
            json=body,
        ).status_code
        == 201
    )
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json=body,
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Menu code already exists"

    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.parent_{random_lower_string()[:8]}",
            "title": "缺父级",
            "parent_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Parent menu not found"


def test_update_menu_fields_and_reject_cycles(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    parent_code = f"test.p_{random_lower_string()[:8]}"
    parent = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={"code": parent_code, "title": "父目录"},
    ).json()
    child_code = f"test.c_{random_lower_string()[:8]}"
    child = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": child_code,
            "title": "子目录",
            "parent_id": parent["id"],
        },
    ).json()

    permission_id = str(
        db.exec(select(Permission).where(Permission.code == "system:role:read"))
        .one()
        .id
    )
    r = client.put(
        f"{settings.API_V1_STR}/menus/{child['id']}",
        headers=superuser_token_headers,
        json={
            "title": "改名目录",
            "visibility_permission_id": permission_id,
            "weight": 42,
            "status": False,
        },
    )
    assert r.status_code == 200
    updated = r.json()
    assert updated["title"] == "改名目录"
    assert updated["visibility_permission_id"] == permission_id
    assert updated["weight"] == 42
    assert updated["status"] is False

    # 不能把父级设置成自己的后代
    r = client.put(
        f"{settings.API_V1_STR}/menus/{parent['id']}",
        headers=superuser_token_headers,
        json={"parent_id": child["id"]},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Parent menu cannot be a descendant"


def test_update_tab_menu_fields(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"test.tabupd_{random_lower_string()[:8]}"
    created = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": code,
            "title": "原始页面",
            "menu_item_type": "tab",
            "path": "test/orig",
        },
    ).json()
    r = client.put(
        f"{settings.API_V1_STR}/menus/{created['id']}",
        headers=superuser_token_headers,
        json={
            "title": "改名页面",
            "path": "test/renamed",
            "component": "custom.component",
        },
    )
    assert r.status_code == 200
    updated = r.json()
    assert updated["title"] == "改名页面"
    assert updated["path"] == "test/renamed"
    assert updated["component"] == "custom.component"


def test_update_tab_menu_keeps_default_component_in_sync_with_code(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    code = f"test.sync_{random_lower_string()[:8]}"
    created = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": code,
            "title": "同步组件",
            "menu_item_type": "tab",
            "path": "test/sync",
        },
    ).json()
    new_code = f"test.sync2_{random_lower_string()[:8]}"
    r = client.put(
        f"{settings.API_V1_STR}/menus/{created['id']}",
        headers=superuser_token_headers,
        json={"code": new_code},
    )
    assert r.status_code == 200
    assert r.json()["component"] == new_code


def test_delete_menu_via_api_lifts_children(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    parent_code = f"test.del_p_{random_lower_string()[:8]}"
    parent = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={"code": parent_code, "title": "待删目录"},
    ).json()
    child_code = f"test.del_c_{random_lower_string()[:8]}"
    child = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": child_code,
            "title": "保留子级",
            "parent_id": parent["id"],
        },
    ).json()

    r = client.delete(
        f"{settings.API_V1_STR}/menus/{parent['id']}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    r = client.get(
        f"{settings.API_V1_STR}/menus/{child['id']}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    assert r.json()["parent_id"] is None


def test_menu_routes_require_permissions(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(f"{settings.API_V1_STR}/menus/", headers=normal_user_token_headers)
    assert r.status_code == 403
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=normal_user_token_headers,
        json={"code": "test.noperm", "title": "无权限"},
    )
    assert r.status_code == 403


def test_menu_read_permission_cannot_create(client: TestClient, db: Session) -> None:
    headers = authentication_token_from_username(
        client=client,
        username=random_lower_string()[:20],
        permission_codes=["system:menu:read"],
        db=db,
    )
    assert (
        client.get(f"{settings.API_V1_STR}/menus/", headers=headers).status_code == 200
    )
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=headers,
        json={"code": "test.readonly", "title": "只读"},
    )
    assert r.status_code == 403


def test_seed_menus_include_core_entries_with_lucide_icons(db: Session) -> None:
    from app.models import Menu

    menus = db.exec(select(Menu)).all()
    by_code = {menu.code: menu for menu in menus}
    expected = {
        "dashboard",
        "system.users",
        "system.roles",
        "system.permissions",
        "system.menus",
        "system.operation-logs",
        "routine.user-info",
        "routine.config",
        "routine.attachments",
    }
    assert expected <= set(by_code)
    for code in expected:
        menu = by_code[code]
        assert menu.icon is not None
        assert menu.icon.startswith("i-lucide-")
        if menu.menu_item_type == "tab":
            assert menu.component is not None
            assert "/" not in menu.component
            assert not menu.component.endswith(".vue")


def test_create_menu_rejects_non_lucide_icon(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.post(
        f"{settings.API_V1_STR}/menus/",
        headers=superuser_token_headers,
        json={
            "code": f"test.icon_{random_lower_string()[:8]}",
            "title": "旧图标",
            "icon": "fa fa-cog",
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Menu icon must use i-lucide-*"
