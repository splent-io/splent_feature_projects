"""A project's stored description reaches the page cleaned, its title stays data.

The detail page printed the description with | safe, so anyone who could
edit a project could put a script on the public page, and on the preview of
a draft the panel's accounts open. It now goes through the framework's
rich_text filter, which keeps the formatting an editor writes and drops
scripts, event handlers and javascript: links.

The delete button in the panel wrote the project's title inside its inline
confirm(), so a title with a quote ended the script's string and the rest of
the title ran as script. The title now travels in a data attribute the
confirm reads.
"""

from html.parser import HTMLParser

import pytest
from flask import render_template_string

from splent_framework.db import db
from splent_io.splent_feature_auth.repositories import UserRepository
from splent_io.splent_feature_projects import projects_bp
from splent_io.splent_feature_projects.models import Project

# Ordinary formatting, then the three ways a stored body could run a script.
# Each hostile part carries a marker the page must not show.
BODY = (
    "<p>Plain <strong>bold</strong> and <em>italic</em> text with "
    '<a href="https://example.org/docs">a link</a>.</p>'
    "<ul><li>One item</li></ul>"
    '<script>document.title = "stored-script"</script>'
    '<img src="/static/photo.png" alt="A photo" '
    "onerror=\"alert('stored-onerror')\">"
    "<a href=\"javascript:alert('stored-js-link')\">A bad link</a>"
)

# What the cleaned body keeps, as the page writes it.
KEPT = (
    "<strong>bold</strong>",
    "<em>italic</em>",
    'href="https://example.org/docs"',
    "<li>One item</li>",
    'src="/static/photo.png"',
    "A bad link",
)

DROPPED = ("stored-script", "stored-onerror", "stored-js-link")

# A title that would end a single or a double quoted string, and the form.
TITLE = "Open \"science\" and what's ours </form><script>alert('title')</script>"


class _Forms(HTMLParser):
    """The attributes of every form on a page, decoded as a browser does."""

    def __init__(self):
        super().__init__()
        self.forms = []

    def handle_starttag(self, tag, attrs):
        if tag == "form":
            self.forms.append(dict(attrs))


def _form(html, action):
    parser = _Forms()
    parser.feed(html)
    return next(form for form in parser.forms if form.get("action") == action)


def _assert_cleaned(html):
    for kept in KEPT:
        assert kept in html
    for marker in DROPPED:
        assert marker not in html


@pytest.fixture(autouse=True)
def _own_gate(no_access_policies):
    """The panel's own roles decide, with no access policy."""


@pytest.fixture(autouse=True)
def _own_templates(test_client, monkeypatch):
    """The routes draw this feature's own template files.

    A refinement may override them (research_projects overrides every one in
    diversolab_app), and its own suite checks the files it ships. The routes
    still run as they do and hand the template what they always hand it, but
    the file drawn is the one this feature ships.
    """
    from splent_io.splent_feature_projects import routes

    env = test_client.application.jinja_env

    def render(name, **context):
        source, _filename, _uptodate = projects_bp.jinja_loader.get_source(env, name)
        return render_template_string(source, **context)

    monkeypatch.setattr(routes, "render_template", render)


def _project(test_client, slug, published, title="Open Science", description=BODY):
    with test_client.application.app_context():
        project = Project(
            title=title, slug=slug, description=description, published=published
        )
        db.session.add(project)
        db.session.commit()
        return project.id


def _sign_in_as_admin(test_client):
    with test_client.application.app_context():
        user = UserRepository().create(
            email="stored-html-projects@example.com",
            password="analytical",
            active=True,
            role="admin",
        )
        user_id = user.id
    with test_client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def test_the_public_page_cleans_the_stored_description(test_client):
    _project(test_client, "open-science", published=True)
    response = test_client.get("/projects/open-science")
    assert response.status_code == 200
    _assert_cleaned(response.get_data(as_text=True))


def test_the_preview_of_a_draft_cleans_the_stored_description(test_client):
    _project(test_client, "unannounced", published=False)
    _sign_in_as_admin(test_client)
    response = test_client.get("/projects/unannounced")
    assert response.status_code == 200
    _assert_cleaned(response.get_data(as_text=True))


def test_the_delete_confirm_reads_a_quoted_title_as_data(test_client):
    project_id = _project(
        test_client, "quoted", published=True, title=TITLE, description="<p>x</p>"
    )
    _sign_in_as_admin(test_client)
    response = test_client.get("/admin/projects")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    form = _form(html, f"/admin/projects/{project_id}/delete")
    # The script is the same whatever the title, and the title is its text.
    assert "onsubmit" not in form  # the framework's data-confirm asks
    assert form["data-confirm"] == f"Remove {TITLE}?"
