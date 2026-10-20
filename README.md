# splent_feature_projects

The `projects` feature of a [SPLENT](https://splent.io) product line.

A SPLENT feature is a Python package that a product composes with others:
its models, routes, services, templates and hooks are registered when the
product starts. What this feature provides and requires is listed in the
`[tool.splent.contract]` section of `pyproject.toml`, which
`splent feature:contract --write` keeps in sync with the source.

## What it does

Projects, active and past. `/projects` lists the published projects grouped
by status, and `/projects/<slug>` shows one of them. A project that is not
published stays out of the list, and its page answers 404 to everyone but
the panel's accounts, who see it with a notice that it is a draft.

The panel manages the projects at `/admin/projects`, where they are added,
edited, moved to another group and deleted. The admin form follows the
columns of the `Project` model, so the fields a refinement adds to it (an
acronym, a funding agency, dates) are saved with no change here.

## Access

The published list and detail pages are public. The page of a draft opens
only to accounts with the `admin` or `staff` role, so the panel can check it
before publishing, and it says that the public cannot see it. Everyone else
gets 404. The notice is a flashed message that the page layout shows, so
it stays when a refinement overrides the detail template.

The screens under `/admin/projects` open to accounts with the `admin` or
`staff` role, and the sidebar shows their link to those accounts only. Any
other signed-in account gets 403, and a visitor who is not signed in is
sent to the login page.

The roles are `PANEL_ROLES` in `routes.py`. No setting changes them, and a
refinement cannot replace these views, because a route it adds may not
repeat one of theirs. Another feature can decide for these screens instead
by registering an access policy for the prefix `projects.admin` with
`register_access_policy` (splent_framework 1.20.0), for example to let a
group of accounts manage only this section. The policy answers True to let
an account in, False to refuse it, or None to leave the decision to the
roles. The sidebar link and the preview of a draft follow the roles alone,
so an account a policy lets in opens the screens by their address.

The `staff` role opens every panel screen that asks for `PANEL_ROLES`, not
only this one, so give it to an account trusted with all of them. An
account meant to manage only this section keeps the `user` role and gets in
through a policy.

## Use it in a product

```bash
splent feature:add splent_feature_projects
```

## Develop

```bash
splent feature:test splent_feature_projects
splent feature:contract splent_feature_projects
```

## Release

```bash
splent feature:release splent_feature_projects --dry-run --bump patch
splent feature:release splent_feature_projects
```

The first command rehearses the release and changes nothing. The second
publishes it to the git forge and to PyPI, and a PyPI version is permanent.
