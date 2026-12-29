from flask import request, url_for
from flask_babel import gettext as _

from splent_framework.decorators.decorators import has_role
from splent_framework.hooks.template_hooks import register_template_hook
from splent_framework.roles import PANEL_ROLES


def projects_admin_link():
    """Sidebar entry for the Projects management screen (the WP-plugin pattern).

    Drawn for the accounts the screen lets in. Asking with the endpoint the
    link opens makes it follow an access policy another feature registers.
    """
    if not has_role(*PANEL_ROLES, endpoint="projects.admin_index"):
        return ""
    active = (
        "active"
        if request.endpoint and request.endpoint.startswith("projects.admin")
        else ""
    )
    return (
        f'<li class="sidebar-item {active}">'
        f'<a class="sidebar-link" href="{url_for("projects.admin_index")}">'
        '<i class="align-middle" data-feather="folder"></i> '
        f'<span class="align-middle">{_("Projects")}</span>'
        "</a>"
        "</li>"
    )


register_template_hook("layout.authenticated_sidebar", projects_admin_link)
