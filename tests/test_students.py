import pytest


def new_student(client, email="neo@example.com", name="Neo Anderson", age=25):
    return client.post("/students/", json={"name": name, "email": email, "age": age})


# --- Bug 1: search was case-sensitive -------------------------------------------
@pytest.mark.parametrize("query", ["Neo Anderson", "neo anderson", "NEO ANDERSON", "  neo anderson "])
def test_search_ignores_case_and_spaces(client, query):
    new_student(client)
    response = client.get("/students/search", params={"name": query})
    assert response.status_code == 200
    assert response.json()["email"] == "neo@example.com"


def test_search_unknown_name_is_404(client):
    assert client.get("/students/search", params={"name": "Nobody Here"}).status_code == 404


# --- Bug 2: emails differing only by case were both accepted ---------------------
def test_email_is_stored_lowercase(client):
    response = new_student(client, email="  Neo@Example.COM ")
    assert response.status_code == 201
    assert response.json()["email"] == "neo@example.com"


def test_duplicate_email_with_different_case_is_rejected(client):
    assert new_student(client, email="Dup@x.com").status_code == 201
    assert new_student(client, email="dup@X.COM", name="Other").status_code == 409


@pytest.mark.parametrize("bad_email", ["@@@", "no-at-sign", "a@b", "a b@c.com"])
def test_invalid_email_is_422(client, bad_email):
    assert new_student(client, email=bad_email).status_code == 422


def test_patch_also_normalizes_email(client):
    student_id = new_student(client).json()["id"]
    response = client.patch(f"/students/{student_id}", json={"email": "NEW@Example.com"})
    assert response.status_code == 200
    assert response.json()["email"] == "new@example.com"


# --- Bug 3: unrealistic ages were accepted ---------------------------------------
@pytest.mark.parametrize("age, expected", [(1, 201), (120, 201), (0, 422), (121, 422), (500, 422)])
def test_age_bounds(client, age, expected):
    assert new_student(client, age=age).status_code == expected
