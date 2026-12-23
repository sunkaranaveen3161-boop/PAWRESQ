from app.models.notification import NotificationType
from app.models.user import UserRole
from app.services import notification_service
from tests.conftest import API, auth_header, login


def test_notification_endpoints(client, make_user, db_session):
    u = make_user("n@example.com")
    other = make_user("n2@example.com")
    h = auth_header(login(client, "n@example.com"))
    oh = auth_header(login(client, "n2@example.com"))
    for i in range(3):
        notification_service.notify(db_session, u.id, NotificationType.EMERGENCY_SUBMITTED,
                                    f"Title {i}", "msg", "EMERGENCY_REPORT", i)
    notification_service.notify(db_session, other.id, NotificationType.EMERGENCY_SUBMITTED, "Other", "msg")
    db_session.commit()

    assert client.get(f"{API}/notifications/unread-count", headers=h).json() == {"unread": 3}
    page = client.get(f"{API}/notifications?page_size=2", headers=h).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert page["items"][0]["title"] == "Title 2"  # newest first

    nid = page["items"][0]["id"]
    assert client.put(f"{API}/notifications/{nid}/read", headers=oh).status_code == 404  # not theirs
    r = client.put(f"{API}/notifications/{nid}/read", headers=h)
    assert r.status_code == 200 and r.json()["is_read"] is True
    assert client.get(f"{API}/notifications/unread-count", headers=h).json() == {"unread": 2}
    assert client.get(f"{API}/notifications?unread_only=true", headers=h).json()["total"] == 2

    assert client.put(f"{API}/notifications/read-all", headers=h).json()["message"].startswith("2 ")
    assert client.get(f"{API}/notifications/unread-count", headers=h).json() == {"unread": 0}
    assert client.get(f"{API}/notifications/unread-count", headers=oh).json() == {"unread": 1}
    assert client.get(f"{API}/notifications").status_code == 401


def test_notify_admins_skips_inactive_and_excluded(client, make_user, db_session):
    a1 = make_user("a1@example.com", role=UserRole.ADMIN)
    a2 = make_user("a2@example.com", role=UserRole.ADMIN)
    a3 = make_user("a3@example.com", role=UserRole.ADMIN)
    from app.models.user import AccountStatus
    a3.account_status = AccountStatus.INACTIVE
    db_session.commit()
    n = notification_service.notify_admins(db_session, NotificationType.NEW_EMERGENCY, "t", "m",
                                           exclude_user_id=a2.id)
    db_session.commit()
    assert n == 1
    assert notification_service.unread_count(db_session, a1) == 1
    assert notification_service.unread_count(db_session, a2) == 0
