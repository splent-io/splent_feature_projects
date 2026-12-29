"""A project's addresses are checked on save and drawn through safe_url.

The form stored whatever link and image address it was given, and the
pages put them in an href and in a src, so a javascript: link saved there
ran in the browser of whoever clicked it. The form now refuses an address
the framework's is_safe_url refuses, with a message, and shows the form
again with what was typed. Every page also draws a stored address through
the safe_url filter, so one written before the form checked it points
nowhere.
"""

from html.parser import HTMLParser

import pytest
from flask import render_template_string
from flask_babel import gettext
from markupsafe import escape

from splent_framework.db import db
from splent_io.splent_feature_auth.repositories import UserRepository
from splent_io.splent_feature_projects import projects_bp
from splent_io.splent_feature_projects.models import Project

BAD = "javascript:alert('stored')"

REFUSED = {
    "link": "The link must start with http:// or https://.",
    "image": (
        "The image URL must start with http:// or https://, or be a path on this site."
    ),
}


class _Elements(HTMLParser):
    """The attributes of every a and img on a page, decoded as a browser does."""

    def __init__(self):
        super().__init__()
        self.links = []
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))
        elif tag == "img":
            self.images.append(dict(attrs))


def _elements(html):
    parser = _Elements()
    parser.feed(html)
    return parser


@pytest.fixture(autouse=True)
def _own_gate(no_access_policies):
    """The panel's own roles decide, with no access policy."""


@pytest.fixture(autouse=True)
def _own_templates(test_client, monkeypatch):
    """The routes draw this feature's own template files.

    A refinement may override them (one in a product overrides every one),
    and its own suite checks the files it ships. The routes
    still run as they do and hand the template what they always hand it, but
    the file drawn is the one this feature ships.
    """
    from splent_framework.admin import panel

    env = test_client.application.jinja_env

    def render(name, **context):
        source, _filename, _uptodate = projects_bp.jinja_loader.get_source(env, name)
        return render_template_string(source, **context)

    monkeypatch.setattr(panel, "render_template", render)


def _translated(test_client, message):
    """``message`` in the language the product answers in, as a page shows it."""
    with test_client.application.test_request_context():
        return str(escape(gettext(message)))


def _sign_in_as_admin(test_client):
    with test_client.application.app_context():
        user = UserRepository().create(
            email="addresses-projects@example.com",
            password="analytical",
            active=True,
            role="admin",
        )
        user_id = user.id
    with test_client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def _project(test_client, **fields):
    with test_client.application.app_context():
        project = Project(
            title="Open Science", slug="open-science", published=True, **fields
        )
        db.session.add(project)
        db.session.commit()
        return project.id


def _get(test_client, project_id):
    with test_client.application.app_context():
        return db.session.get(Project, project_id)


# =====================================================================
# The form refuses an address the pages would run
# =====================================================================
@pytest.mark.parametrize("field", sorted(REFUSED))
def test_a_new_project_with_a_javascript_address_is_not_created(test_client, field):
    _sign_in_as_admin(test_client)

    response = test_client.post(
        "/admin/projects/new",
        data={
            "title": "Open Data",
            "summary": "Data for everyone",
            field: BAD,
            "published": "on",
        },
    )

    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert _translated(test_client, REFUSED[field]) in html
    # The form comes back with what was typed.
    assert 'value="Open Data"' in html
    assert ">Data for everyone</textarea>" in html
    assert f'value="{escape(BAD)}"' in html
    with test_client.application.app_context():
        assert Project.query.count() == 0


@pytest.mark.parametrize("field", sorted(REFUSED))
def test_editing_a_project_with_a_javascript_address_changes_nothing(
    test_client, field
):
    project_id = _project(test_client, **{field: "https://keep.example/x"})
    _sign_in_as_admin(test_client)

    response = test_client.post(
        f"/admin/projects/{project_id}/edit",
        data={"title": "Renamed", field: BAD, "published": "on"},
    )

    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert _translated(test_client, REFUSED[field]) in html
    assert 'value="Renamed"' in html
    project = _get(test_client, project_id)
    assert project.title == "Open Science"
    assert getattr(project, field) == "https://keep.example/x"


def test_an_https_link_and_a_site_path_image_are_stored(test_client):
    project_id = _project(test_client)
    _sign_in_as_admin(test_client)

    response = test_client.post(
        f"/admin/projects/{project_id}/edit",
        data={
            "title": "Open Science",
            "link": "https://open-science.example",
            "image": "/static/uploads/open.png",
            "published": "on",
        },
    )

    assert response.status_code == 302
    project = _get(test_client, project_id)
    assert project.link == "https://open-science.example"
    assert project.image == "/static/uploads/open.png"


@pytest.mark.parametrize("screen", ["new", "{id}/edit"])
def test_a_project_without_a_title_keeps_what_was_typed(test_client, screen):
    project_id = _project(test_client)
    _sign_in_as_admin(test_client)

    response = test_client.post(
        "/admin/projects/" + screen.format(id=project_id),
        data={"title": " ", "summary": "Typed at length"},
    )

    assert response.status_code == 400
    assert "Typed at length" in response.get_data(as_text=True)
    with test_client.application.app_context():
        assert Project.query.one().summary == ""


# =====================================================================
# An address stored before the form checked it points nowhere
# =====================================================================
def test_the_detail_page_draws_stored_javascript_addresses_empty(test_client):
    _project(test_client, link=BAD, image=BAD)

    html = test_client.get("/projects/open-science").get_data(as_text=True)

    assert "javascript:" not in html
    page = _elements(html)
    assert any(a.get("href") == "" for a in page.links)
    assert any(img.get("src") == "" for img in page.images)


@pytest.mark.parametrize("path", ["/projects", "/admin/projects"])
def test_the_lists_draw_a_stored_javascript_image_empty(test_client, path):
    _project(test_client, image=BAD, status="active")
    _sign_in_as_admin(test_client)

    html = test_client.get(path).get_data(as_text=True)

    assert "javascript:" not in html
    assert any(img.get("src") == "" for img in _elements(html).images)


def test_stored_https_addresses_are_kept(test_client):
    _project(
        test_client,
        link="https://open-science.example",
        image="https://cdn.example.org/open.png",
    )

    page = _elements(test_client.get("/projects/open-science").get_data(as_text=True))

    assert "https://open-science.example" in {a.get("href") for a in page.links}
    assert "https://cdn.example.org/open.png" in {img.get("src") for img in page.images}
