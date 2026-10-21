import re
from types import SimpleNamespace

from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_babel import gettext as _

from splent_io.splent_feature_projects import projects_bp
from splent_io.splent_feature_projects.models import Project
from splent_framework.decorators.decorators import has_role, role_required
from splent_framework.db import db
from splent_framework.rich_text import is_safe_url
from splent_framework.services.service_locator import service_proxy

# Only the panel's accounts manage this content, staff included (as in media).
PANEL_ROLES = ("admin", "staff")

projects_service = service_proxy("ProjectsService")


# =====================================================================
# PUBLIC
# =====================================================================
@projects_bp.route("/projects", methods=["GET"])
def index():
    grouped = projects_service.grouped_by_status()
    return render_template("projects/list.html", grouped=grouped)


@projects_bp.route("/projects/<slug>", methods=["GET"])
def detail(slug):
    project = projects_service.get_by_slug(slug)
    # A draft stays off the public site, as on the list. The accounts that
    # open the panel's project screens still open it here to check it before
    # publishing, told that it is one. Asking with the admin endpoint makes
    # the preview follow an access policy another feature registers for
    # those screens, and the slug in view_args lets that policy decide for
    # each project. The notice is flashed for the shell to show, so it stays
    # when a refinement overrides the detail template.
    if project is None or not (
        project.published
        or has_role(
            *PANEL_ROLES, endpoint="projects.admin_index", view_args={"slug": slug}
        )
    ):
        abort(404)
    if not project.published:
        flash(_("This project is a draft and is not visible to the public."), "warning")
    return render_template("projects/detail.html", project=project)


# =====================================================================
# ADMIN, the feature's own management screens (the "plugin" pattern)
# =====================================================================
# Known status values that always appear first, in this order; any extra
# values found in the data follow afterwards.
KNOWN_STATUSES = ["active", "past"]


def _slugify(value):
    base = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return base or "project"


def _unique_slug(title, exclude_id=None):
    base = _slugify(title)
    slug, i = base, 2
    while True:
        q = Project.query.filter_by(slug=slug)
        if exclude_id:
            q = q.filter(Project.id != exclude_id)
        if not q.first():
            return slug
        slug, i = f"{base}-{i}", i + 1


def _ordered_groups():
    """All projects (incl. drafts) grouped by status; known statuses first."""
    grouped = {}
    for p in Project.query.order_by(Project.order.asc(), Project.title.asc()).all():
        grouped.setdefault(p.status or "active", []).append(p)
    ordered = {g: grouped.pop(g) for g in KNOWN_STATUSES if g in grouped}
    ordered.update(grouped)
    return ordered


def _known_groups():
    existing = [s[0] for s in db.session.query(Project.status).distinct().all() if s[0]]
    seen, out = set(), []
    for g in KNOWN_STATUSES + existing:
        if g and g not in seen:
            seen.add(g)
            out.append(g)
    return out


def _form_to_data(form):
    """Map the submitted form to the Project columns.

    Iterates the model's columns so the admin form adapts automatically to
    whatever fields the model exposes, including the ones the
    research_projects refinement adds (acronym, funding_agency, dates and so
    on). Only columns present in the form are set.
    """
    import datetime

    data = {}
    for col in Project.__table__.columns:
        name = col.name
        if name in ("id", "slug"):
            continue
        ctype = col.type
        if isinstance(ctype, db.Boolean):
            data[name] = name in form  # checkbox present -> True
        elif name in form:
            raw = form.get(name)
            if isinstance(ctype, db.Integer):
                data[name] = int(raw or 0)
            elif isinstance(ctype, db.Date):
                data[name] = datetime.date.fromisoformat(raw) if raw else None
            else:
                data[name] = (raw or "").strip()
    data.setdefault("title", "")
    data.setdefault("status", "active")
    return data


def _address_errors(data):
    """Why the addresses in ``data`` cannot be stored, as messages for the form.

    The link goes into an href and the image into a src of the public
    pages, so an address the framework's is_safe_url refuses, javascript:
    or data: among them, is never stored. The pages draw them through
    safe_url as well, for what was stored before.
    """
    errors = []
    if not is_safe_url(data.get("link")):
        errors.append(_("The link must start with http:// or https://."))
    if not is_safe_url(data.get("image")):
        errors.append(
            _(
                "The image URL must start with http:// or https://, "
                "or be a path on this site."
            )
        )
    return errors


def _form_again(project, data, errors):
    """The project form once more, with the errors and what was typed.

    Nothing is stored. Editing, a field the form did not post keeps the
    project's stored value, so a refinement's columns show as they were.
    """
    for error in errors:
        flash(error, "danger")
    values = {}
    if project is not None:
        values = {
            col.name: getattr(project, col.name) for col in Project.__table__.columns
        }
    values.update(data)
    return render_template(
        "projects/admin/form.html",
        project=project,
        submitted=SimpleNamespace(**values),
        known_groups=_known_groups(),
    )


@projects_bp.route("/admin/projects", methods=["GET"])
@role_required(*PANEL_ROLES)
def admin_index():
    return render_template(
        "projects/admin/list.html",
        groups=_ordered_groups(),
        known_groups=_known_groups(),
    )


@projects_bp.route("/admin/projects/new", methods=["GET", "POST"])
@role_required(*PANEL_ROLES)
def admin_new():
    if request.method == "POST":
        data = _form_to_data(request.form)
        if not data["title"]:
            flash("Title is required.", "danger")
            return redirect(url_for("projects.admin_new"))
        errors = _address_errors(data)
        if errors:
            return _form_again(None, data, errors)
        data["slug"] = _unique_slug(data["title"])
        db.session.add(Project(**data))
        db.session.commit()
        flash(f"Added {data['title']}.", "success")
        return redirect(url_for("projects.admin_index"))
    return render_template(
        "projects/admin/form.html", project=None, known_groups=_known_groups()
    )


@projects_bp.route("/admin/projects/<int:project_id>/edit", methods=["GET", "POST"])
@role_required(*PANEL_ROLES)
def admin_edit(project_id):
    project = Project.query.get_or_404(project_id)
    if request.method == "POST":
        data = _form_to_data(request.form)
        if not data["title"]:
            flash("Title is required.", "danger")
            return redirect(url_for("projects.admin_edit", project_id=project_id))
        errors = _address_errors(data)
        if errors:
            return _form_again(project, data, errors)
        if data["title"] != project.title:
            data["slug"] = _unique_slug(data["title"], exclude_id=project.id)
        for key, value in data.items():
            setattr(project, key, value)
        db.session.commit()
        flash(f"Updated {project.title}.", "success")
        return redirect(url_for("projects.admin_index"))
    return render_template(
        "projects/admin/form.html", project=project, known_groups=_known_groups()
    )


@projects_bp.route("/admin/projects/<int:project_id>/move", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_move(project_id):
    project = Project.query.get_or_404(project_id)
    new_group = (request.form.get("group") or "").strip()
    if new_group and new_group != project.status:
        project.status = new_group
        db.session.commit()
        flash(f"Moved {project.title} to {new_group}.", "success")
    return redirect(url_for("projects.admin_index"))


@projects_bp.route("/admin/projects/<int:project_id>/delete", methods=["POST"])
@role_required(*PANEL_ROLES)
def admin_delete(project_id):
    project = Project.query.get_or_404(project_id)
    title = project.title
    db.session.delete(project)
    db.session.commit()
    flash(f"Removed {title}.", "success")
    return redirect(url_for("projects.admin_index"))
