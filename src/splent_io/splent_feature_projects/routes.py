from flask import render_template
from flask_babel import gettext as _

from splent_io.splent_feature_projects import projects_bp
from splent_io.splent_feature_projects.models import Project
from splent_framework.admin import Panel
from splent_framework.content import public_or_preview
from splent_framework.decorators.decorators import role_required
from splent_framework.rich_text import is_safe_url
from splent_framework.roles import PANEL_ROLES
from splent_framework.services.service_locator import service_proxy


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
    public_or_preview(
        project,
        project is not None and project.published,
        endpoint="projects.admin_index",
        view_args={"slug": slug},
        notice=_("This project is a draft and is not visible to the public."),
        roles=PANEL_ROLES,
    )
    return render_template("projects/detail.html", project=project)


# =====================================================================
# ADMIN, the feature's own management screens (the "plugin" pattern)
# =====================================================================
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


panel = Panel(
    projects_bp,
    Project,
    group="status",
    groups=["active", "past"],
    check=_address_errors,
)
admin = projects_bp.group("/admin/projects", role_required(*PANEL_ROLES))


@admin.get("")
def admin_index():
    return panel.index()


@admin.route("/new", methods=["GET", "POST"])
def admin_new():
    return panel.new()


@admin.route("/<int:project_id>/edit", methods=["GET", "POST"])
def admin_edit(project_id):
    return panel.edit(project_id)


@admin.post("/<int:project_id>/move")
def admin_move(project_id):
    return panel.move(project_id)


@admin.post("/<int:project_id>/delete")
def admin_delete(project_id):
    return panel.delete(project_id)
