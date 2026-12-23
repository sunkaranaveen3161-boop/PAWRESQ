"""Lost & Found (Milestone 5). CLIP and ChromaDB are replaced by fakes: each test photo carries
a label, and the fake embedder maps labels to fixed vectors with known cosine similarities."""
import math
import os
from datetime import date, timedelta

import pytest

from app.ai.image_matching import ImageMatcher, get_image_matcher
from app.core.config import get_settings
from app.main import app
from app.models.lost_found import LostFoundReport
from app.models.user import UserRole
from app.services import lost_found_matching as lfm
from tests.conftest import API, auth_header, login

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 200
HYD = (17.4401, 78.3489)  # base location; 0.01 deg latitude ~ 1.1 km


def _unit(*xs):
    n = math.sqrt(sum(x * x for x in xs))
    return [x / n for x in xs]


# cos(rex, rex_again) = 0.95, cos(rex, lookalike) = 0.82, cos(rex, other) = 0, cat is separate
VECTORS = {
    "rex": _unit(1, 0, 0, 0),
    "rex_again": _unit(0.95, math.sqrt(1 - 0.95 ** 2), 0, 0),
    "lookalike": _unit(0.82, 0, math.sqrt(1 - 0.82 ** 2), 0),
    "other": _unit(0, 1, 0, 0),
    "kitty": _unit(0, 0, 0, 1),
}


class FakeEmbedder:
    def __init__(self):
        self.fail = False
        self.calls = 0

    def embed(self, images):
        self.calls += 1
        if self.fail:
            raise RuntimeError("model crashed")
        return [VECTORS[img.split(b"LABEL=")[1].decode()] for img in images]


class FakeIndex:
    def __init__(self):
        self.items = {}

    def upsert(self, ids, vectors, metadatas):
        for i, v, m in zip(ids, vectors, metadatas):
            self.items[i] = (v, m)

    def query(self, vector, where, n):
        conds = where["$and"]
        hits = [(i, sum(a * b for a, b in zip(vector, v)), m) for i, (v, m) in self.items.items()
                if all(m[k] == val for c in conds for k, val in c.items())]
        return sorted(hits, key=lambda h: h[1], reverse=True)[:n]

    def delete_report(self, report_id):
        self.items = {i: x for i, x in self.items.items() if x[1]["report_id"] != report_id}

    def clear(self):
        self.items = {}


@pytest.fixture()
def matcher():
    m = ImageMatcher(FakeEmbedder(), FakeIndex())
    app.dependency_overrides[get_image_matcher] = lambda: m
    yield m
    app.dependency_overrides.pop(get_image_matcher, None)


def _user(client, make_user, email, role=UserRole.USER):
    make_user(email, role=role)
    return auth_header(login(client, email))


def _photo(client, h, label="rex", purpose="LOST_FOUND_IMAGE") -> int:
    data = JPEG + b"LABEL=" + label.encode()
    p = client.post(f"{API}/uploads/presign", headers=h, json={
        "purpose": purpose, "filename": "pet.jpg", "content_type": "image/jpeg", "file_size": len(data)})
    assert p.status_code == 201, p.text
    body = p.json()
    assert client.put(body["upload_url"], content=data, headers=body["headers"]).status_code == 200
    assert client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]}).status_code == 200
    return body["upload_id"]


def _body(image_ids, report_type="LOST", **extra):
    return {
        "report_type": report_type, "animal_type": "DOG", "animal_name": "Rex", "breed": "Labrador mix",
        "colour": "Brown with white chest", "latitude": HYD[0], "longitude": HYD[1],
        "location_description": "Near Gachibowli stadium", "incident_date": str(date.today() - timedelta(days=1)),
        "image_upload_ids": image_ids, **extra,
    }


def _post(client, h, report_type="LOST", label="rex", status_code=201, **extra):
    r = client.post(f"{API}/lost-found", headers=h, json=_body([_photo(client, h, label)], report_type, **extra))
    assert r.status_code == status_code, r.text
    return r.json()


def _detail(client, h, rid, db_session):
    db_session.expire_all()  # the background job wrote through its own session
    return client.get(f"{API}/lost-found/{rid}", headers=h).json()


def _notes(client, h, kind):
    items = client.get(f"{API}/notifications?page_size=100", headers=h).json()["items"]
    return [n for n in items if n["notification_type"] == kind]


# ---------------------------------------------------------------------------------- create


def test_create_and_view(client, make_user, db_session, matcher):
    h = _user(client, make_user, "owner@example.com")
    r = _post(client, h, contact_details="  +91 90000 00001  ", animal_name="  ")
    assert r["report_code"] == f"LF-{1000 + r['id']}"
    assert r["status"] == "ACTIVE" and r["matching_status"] == "PENDING"
    assert r["contact_details"] == "+91 90000 00001" and r["animal_name"] is None
    assert len(r["images"]) == 1 and r["thumbnail"]["url"]

    d = _detail(client, h, r["id"], db_session)
    assert d["matching_status"] == "DONE"  # photo indexed, nothing to match yet
    assert len(matcher.index.items) == 1

    # Any logged-in user can see the post and its photo, but not edit it
    other = _user(client, make_user, "stranger@example.com")
    assert client.get(f"{API}/lost-found/{r['id']}", headers=other).status_code == 200
    pid = r["images"][0]["upload_id"]
    assert client.get(f"{API}/uploads/{pid}/download-url", headers=other).status_code == 200
    assert client.put(f"{API}/lost-found/{r['id']}", headers=other, json={"colour": "x"}).status_code == 403
    assert client.get(f"{API}/lost-found/{r['id']}/potential-matches", headers=other).status_code == 403
    assert client.get(f"{API}/lost-found/{r['id']}").status_code == 401
    # The attached photo can't be deleted any more
    assert client.delete(f"{API}/uploads/{pid}", headers=h).json()["code"] == "upload_in_use"


def test_create_validation(client, make_user):
    h = _user(client, make_user, "owner@example.com")
    pid = _photo(client, h)
    bad = [
        _body([]),
        _body([pid, pid]),
        _body([pid], report_type="STOLEN"),
        _body([pid], animal_type="DRAGON"),
        _body([pid], latitude=95),
        _body([pid], location_description="  "),
        _body([pid], incident_date=str(date.today() + timedelta(days=1))),
    ]
    for body in bad:
        assert client.post(f"{API}/lost-found", headers=h, json=body).status_code == 422, body

    # Wrong purpose, someone else's photo, photo already used
    emergency_photo = _photo(client, h, purpose="EMERGENCY_IMAGE")
    other = _user(client, make_user, "other@example.com")
    for ids in ([emergency_photo], [_photo(client, other)]):
        r = client.post(f"{API}/lost-found", headers=h, json=_body(ids))
        assert r.status_code == 400 and r.json()["code"] == "invalid_image"
    assert client.post(f"{API}/lost-found", headers=h, json=_body([pid])).status_code == 201
    assert client.post(f"{API}/lost-found", headers=h, json=_body([pid])).json()["code"] == "invalid_image"


def test_active_report_limit(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "MAX_ACTIVE_LOST_FOUND_PER_USER", 1)
    h = _user(client, make_user, "owner@example.com")
    first = _post(client, h)
    assert _post(client, h, status_code=429)["code"] == "too_many_active_reports"
    client.put(f"{API}/lost-found/{first['id']}/resolve", headers=h, json={"status": "RESOLVED"})
    _post(client, h)


# --------------------------------------------------------------------------------- matching


def test_lost_and_found_are_matched_and_both_notified(client, make_user, db_session, matcher):
    owner = _user(client, make_user, "owner@example.com")
    finder = _user(client, make_user, "finder@example.com")
    lost = _post(client, owner, "LOST", "rex")
    found = _post(client, finder, "FOUND", "rex_again", latitude=HYD[0] + 0.02, colour="brown",
                  breed=None, animal_name=None)

    assert _detail(client, finder, found["id"], db_session)["matching_status"] == "DONE"
    [m_owner] = client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json()
    [m_finder] = client.get(f"{API}/lost-found/{found['id']}/potential-matches", headers=finder).json()
    assert m_owner["id"] == m_finder["id"]
    assert m_owner["other_report"]["id"] == found["id"] and m_finder["other_report"]["id"] == lost["id"]
    assert m_owner["other_report"]["thumbnail"]["url"]
    assert m_owner["image_score"] == pytest.approx(0.95, abs=1e-3)
    assert 2.0 < m_owner["distance_km"] < 2.5
    # 0.7*0.95 + 0.15*(colour agrees 1 + breed unknown 0.5)/2 + 0.15*(1 - 2.2/25)
    assert m_owner["final_score"] == pytest.approx(lfm.final_score(0.95, 0.75, m_owner["distance_km"]), abs=1e-3)

    [n_owner] = _notes(client, owner, "LOST_FOUND_MATCH")
    [n_finder] = _notes(client, finder, "LOST_FOUND_MATCH")
    assert n_owner["related_entity_id"] == lost["id"] and "Rex" in n_owner["title"]
    assert n_finder["related_entity_id"] == found["id"] and lost["report_code"] in n_finder["message"]

    # Running matching again refreshes scores but never notifies twice
    for h, rid in ((owner, lost["id"]), (finder, found["id"])):
        assert client.post(f"{API}/lost-found/{rid}/refresh-matches", headers=h).status_code == 202
    assert len(_notes(client, owner, "LOST_FOUND_MATCH")) == 1
    assert len(_notes(client, finder, "LOST_FOUND_MATCH")) == 1


@pytest.mark.parametrize("change", [
    {"label": "other"},                                         # different-looking animal
    {"latitude": HYD[0] + 0.3},                                 # ~33 km away
    {"incident_date": str(date.today() - timedelta(days=90))},  # found long before it was lost
    {"animal_type": "CAT", "label": "kitty"},                   # different species
])
def test_no_match(client, make_user, db_session, matcher, change):
    owner = _user(client, make_user, "owner@example.com")
    finder = _user(client, make_user, "finder@example.com")
    lost = _post(client, owner, "LOST", "rex")
    label = change.pop("label", "rex_again")
    found = _post(client, finder, "FOUND", label, **change)
    assert _detail(client, finder, found["id"], db_session)["matching_status"] == "DONE"
    assert client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json() == []
    assert _notes(client, owner, "LOST_FOUND_MATCH") == []


def test_lookalike_needs_agreeing_details(client, make_user, matcher):
    """0.82 photo similarity passes the image threshold, but the final score also needs
    colour/breed agreement and closeness."""
    owner = _user(client, make_user, "owner@example.com")
    finder = _user(client, make_user, "finder@example.com")
    lost = _post(client, owner, "LOST", "rex")
    _post(client, finder, "FOUND", "lookalike", colour="black", breed="pug", latitude=HYD[0] + 0.15)
    assert client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json() == []
    _post(client, finder, "FOUND", "lookalike", colour="brown", breed="labrador")
    assert len(client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json()) == 1


def test_own_reports_and_same_type_never_match(client, make_user, matcher):
    owner = _user(client, make_user, "owner@example.com")
    other = _user(client, make_user, "other@example.com")
    lost = _post(client, owner, "LOST", "rex")
    _post(client, owner, "FOUND", "rex_again")   # same person
    _post(client, other, "LOST", "rex_again")    # LOST vs LOST
    assert client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json() == []


def test_unsupported_animal_and_disabled_matching(client, make_user, db_session, matcher):
    h = _user(client, make_user, "owner@example.com")
    bird = _post(client, h, animal_type="BIRD")
    assert _detail(client, h, bird["id"], db_session)["matching_status"] == "NOT_SUPPORTED"
    assert matcher.embedder.calls == 0

    app.dependency_overrides.pop(get_image_matcher)  # IMAGE_MATCHING_ENABLED=false in tests
    dog = _post(client, h)
    assert _detail(client, h, dog["id"], db_session)["matching_status"] == "DISABLED"


def test_failure_is_recorded_and_can_be_retried(client, make_user, db_session, matcher):
    h = _user(client, make_user, "owner@example.com")
    matcher.embedder.fail = True
    r = _post(client, h)
    assert _detail(client, h, r["id"], db_session)["matching_status"] == "FAILED"
    matcher.embedder.fail = False
    client.post(f"{API}/lost-found/{r['id']}/refresh-matches", headers=h)
    assert _detail(client, h, r["id"], db_session)["matching_status"] == "DONE"


def test_dismiss_match(client, make_user, matcher):
    owner = _user(client, make_user, "owner@example.com")
    finder = _user(client, make_user, "finder@example.com")
    stranger = _user(client, make_user, "stranger@example.com")
    lost = _post(client, owner, "LOST", "rex")
    found = _post(client, finder, "FOUND", "rex_again")
    [m] = client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json()

    assert client.post(f"{API}/lost-found/matches/{m['id']}/dismiss", headers=stranger).status_code == 404
    assert client.post(f"{API}/lost-found/matches/{m['id']}/dismiss", headers=owner).status_code == 204
    for h, rid in ((owner, lost["id"]), (finder, found["id"])):
        assert client.get(f"{API}/lost-found/{rid}/potential-matches", headers=h).json() == []
    client.post(f"{API}/lost-found/{lost['id']}/refresh-matches", headers=owner)  # not suggested again
    assert client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json() == []
    assert len(_notes(client, owner, "LOST_FOUND_MATCH")) == 1


# --------------------------------------------------------------------------- update / resolve


def test_reunite_with_match_closes_both(client, make_user, db_session, matcher):
    owner = _user(client, make_user, "owner@example.com")
    finder = _user(client, make_user, "finder@example.com")
    lost = _post(client, owner, "LOST", "rex")
    found = _post(client, finder, "FOUND", "rex_again")
    [m] = client.get(f"{API}/lost-found/{lost['id']}/potential-matches", headers=owner).json()

    r = client.put(f"{API}/lost-found/{lost['id']}/resolve", headers=owner,
                   json={"status": "RESOLVED", "match_id": m["id"]})
    assert r.status_code == 400 and r.json()["code"] == "match_needs_reunited"
    r = client.put(f"{API}/lost-found/{lost['id']}/resolve", headers=owner, json={"status": "REUNITED", "match_id": 999})
    assert r.status_code == 404

    r = client.put(f"{API}/lost-found/{lost['id']}/resolve", headers=owner,
                   json={"status": "REUNITED", "match_id": m["id"]})
    assert r.status_code == 200 and r.json()["status"] == "REUNITED" and r.json()["resolved_at"]
    assert _detail(client, finder, found["id"], db_session)["status"] == "REUNITED"
    [note] = _notes(client, finder, "LOST_FOUND_REUNITED")
    assert note["related_entity_id"] == found["id"]
    assert matcher.index.items == {}  # closed reports leave the index

    assert client.put(f"{API}/lost-found/{lost['id']}/resolve", headers=owner,
                      json={"status": "RESOLVED"}).json()["code"] == "report_not_active"
    assert client.put(f"{API}/lost-found/{lost['id']}", headers=owner,
                      json={"colour": "x"}).json()["code"] == "report_not_active"
    # Closed reports drop out of the default (ACTIVE) list
    assert client.get(f"{API}/lost-found", headers=owner).json()["total"] == 0
    assert client.get(f"{API}/lost-found?status=REUNITED", headers=owner).json()["total"] == 2


def test_update_and_admin_resolve(client, make_user, db_session):
    owner = _user(client, make_user, "owner@example.com")
    admin = _user(client, make_user, "admin@example.com", UserRole.ADMIN)
    r = _post(client, owner)
    u = client.put(f"{API}/lost-found/{r['id']}", headers=owner,
                   json={"colour": " Golden ", "identifying_marks": "Red collar", "animal_name": None})
    assert u.status_code == 200
    assert u.json()["colour"] == "Golden" and u.json()["identifying_marks"] == "Red collar"
    assert u.json()["animal_name"] is None and u.json()["breed"] == "Labrador mix"

    r2 = client.put(f"{API}/lost-found/{r['id']}/resolve", headers=admin, json={"status": "RESOLVED"})
    assert r2.status_code == 200 and r2.json()["status"] == "RESOLVED"
    bad = client.put(f"{API}/lost-found/{r['id']}/resolve", headers=owner, json={"status": "ACTIVE"})
    assert bad.status_code == 422


# ------------------------------------------------------------------------------------ search


def test_search_and_my_reports(client, make_user):
    a = _user(client, make_user, "a@example.com")
    b = _user(client, make_user, "b@example.com")
    near = _post(client, a, "LOST", latitude=HYD[0] + 0.01)
    far = _post(client, b, "FOUND", latitude=HYD[0] + 0.2, breed="Indie", colour="Black")
    cat = _post(client, b, "FOUND", animal_type="CAT", latitude=HYD[0] + 0.05)

    def ids(query):
        r = client.get(f"{API}/lost-found{query}", headers=a)
        assert r.status_code == 200, r.text
        return [x["id"] for x in r.json()["items"]]

    assert ids("") == [cat["id"], far["id"], near["id"]]  # newest first
    assert ids("?report_type=FOUND") == [cat["id"], far["id"]]
    assert ids("?animal_type=CAT") == [cat["id"]]
    assert ids("?breed=indie") == [far["id"]] and ids("?colour=BLACK") == [far["id"]]
    assert ids(f"?lat={HYD[0]}&lng={HYD[1]}&radius_km=10") == [near["id"], cat["id"]]  # nearest first
    page = client.get(f"{API}/lost-found?lat={HYD[0]}&lng={HYD[1]}&radius_km=50", headers=a).json()
    assert page["total"] == 3 and page["items"][0]["distance_km"] == pytest.approx(1.11, abs=0.02)
    assert client.get(f"{API}/lost-found?lat=17", headers=a).json()["code"] == "invalid_location"

    mine = client.get(f"{API}/lost-found/my", headers=b).json()
    assert mine["total"] == 2 and {x["id"] for x in mine["items"]} == {far["id"], cat["id"]}


# ----------------------------------------------------------------------------- pure functions


def test_scoring_helpers():
    assert lfm.final_score(1.0, 1.0, 0) == 1.0
    assert lfm.final_score(0.9, 0.5, 25) == pytest.approx(0.705)

    def r(colour=None, breed=None, d=date(2026, 12, 1)):
        return LostFoundReport(colour=colour, breed=breed, incident_date=d)

    assert lfm.attribute_score(r("Brown", "Lab"), r("brown/white", "labrador")) == 0.5  # words must match exactly
    assert lfm.attribute_score(r("brown"), r("Black")) == 0.25
    assert lfm.attribute_score(r(), r()) == 0.5
    lost = r(d=date(2026, 12, 10))
    assert lfm._dates_compatible(lost, r(d=date(2026, 12, 8)))       # 2-day tolerance
    assert not lfm._dates_compatible(lost, r(d=date(2026, 12, 7)))
    assert not lfm._dates_compatible(lost, r(d=date(2027, 3, 1)))    # > 60 days later


# ---------------------------------------------------------------------- real ChromaDB / CLIP


def test_chroma_index(tmp_path):
    pytest.importorskip("chromadb")
    from app.ai.image_matching import ChromaImageIndex

    index = ChromaImageIndex(str(tmp_path / "chroma"))
    assert index.query(VECTORS["rex"], {"report_type": "FOUND"}, 5) == []  # empty collection
    meta = {"report_type": "FOUND", "animal_type": "DOG", "status": "ACTIVE"}
    index.upsert(["lf-1-1", "lf-2-2", "lf-3-3"], [VECTORS["rex_again"], VECTORS["other"], VECTORS["lookalike"]],
                 [{**meta, "report_id": 1}, {**meta, "report_id": 2}, {**meta, "report_id": 3, "report_type": "LOST"}])
    where = {"$and": [{"report_type": "FOUND"}, {"animal_type": "DOG"}, {"status": "ACTIVE"}]}
    hits = index.query(VECTORS["rex"], where, 10)
    assert [h[0] for h in hits] == ["lf-1-1", "lf-2-2"]
    assert hits[0][1] == pytest.approx(0.95, abs=1e-3) and hits[1][1] == pytest.approx(0.0, abs=1e-3)
    index.delete_report(1)
    assert [h[0] for h in index.query(VECTORS["rex"], where, 10)] == ["lf-2-2"]
    index.clear()
    assert index.query(VECTORS["rex"], where, 10) == []


@pytest.mark.skipif(not os.getenv("PAWRESQ_TEST_CLIP"), reason="set PAWRESQ_TEST_CLIP=1 (downloads ~600 MB once)")
def test_clip_embeddings():
    import io

    from PIL import Image, ImageDraw

    from app.ai.image_matching import ClipEmbedder

    def picture(bg, fg, shift=0, flip=False):
        img = Image.new("RGB", (224, 224), bg)
        d = ImageDraw.Draw(img)
        d.ellipse((40 + shift, 60, 180 + shift, 170), fill=fg)    # body
        d.ellipse((140 + shift, 30, 200 + shift, 90), fill=fg)    # head
        if flip:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        buf = io.BytesIO()
        img.save(buf, "JPEG")
        return buf.getvalue()

    a, a2, b = ClipEmbedder(get_settings().CLIP_MODEL_NAME).embed([
        picture("green", "saddlebrown"), picture("green", "saddlebrown", shift=8, flip=True),
        picture("navy", "white"),
    ])
    assert len(a) == 512 and sum(x * x for x in a) == pytest.approx(1.0, abs=1e-4)
    sim = lambda u, v: sum(x * y for x, y in zip(u, v))  # noqa: E731
    assert sim(a, a2) > sim(a, b)
